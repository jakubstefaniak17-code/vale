#include <Arduino.h>
#include <ArduinoJson.h>
#include <ESP32Servo.h>

// Adjust these pins and limits only after checking the actual pan-tilt mechanism.
constexpr int PAN_PIN = 18;
constexpr int TILT_PIN = 19;
constexpr float PAN_MIN = 55.0f;
constexpr float PAN_MAX = 125.0f;
constexpr float TILT_MIN = 65.0f;
constexpr float TILT_MAX = 115.0f;
constexpr float PAN_SAFE = 90.0f;
constexpr float TILT_SAFE = 90.0f;
constexpr unsigned long WATCHDOG_MS = 750;

Servo panServo;
Servo tiltServo;
unsigned long lastValidCommandAt = 0;
bool movementEnabled = true;

float clampAngle(float value, float minimum, float maximum) {
  return max(minimum, min(maximum, value));
}

void moveSafe() {
  panServo.write(static_cast<int>(PAN_SAFE));
  tiltServo.write(static_cast<int>(TILT_SAFE));
}

void handleLine(const String &line) {
  StaticJsonDocument<192> document;
  const DeserializationError error = deserializeJson(document, line);
  if (error) {
    Serial.println("{\"ok\":false,\"error\":\"invalid_json\"}");
    return;
  }

  const char *command = document["cmd"] | "";
  if (strcmp(command, "stop") == 0) {
    movementEnabled = false;
    moveSafe();
    Serial.println("{\"ok\":true,\"state\":\"stopped\"}");
    return;
  }

  if (strcmp(command, "pose") == 0) {
    movementEnabled = true;
    const float pan = clampAngle(document["pan"] | PAN_SAFE, PAN_MIN, PAN_MAX);
    const float tilt = clampAngle(document["tilt"] | TILT_SAFE, TILT_MIN, TILT_MAX);
    panServo.write(static_cast<int>(pan));
    tiltServo.write(static_cast<int>(tilt));
    lastValidCommandAt = millis();
    Serial.println("{\"ok\":true}");
    return;
  }

  Serial.println("{\"ok\":false,\"error\":\"unknown_command\"}");
}

void setup() {
  Serial.begin(115200);
  panServo.setPeriodHertz(50);
  tiltServo.setPeriodHertz(50);
  panServo.attach(PAN_PIN, 500, 2400);
  tiltServo.attach(TILT_PIN, 500, 2400);
  moveSafe();
  lastValidCommandAt = millis();
}

void loop() {
  if (Serial.available()) {
    const String line = Serial.readStringUntil('\n');
    handleLine(line);
  }

  if (movementEnabled && millis() - lastValidCommandAt > WATCHDOG_MS) {
    movementEnabled = false;
    moveSafe();
    Serial.println("{\"ok\":false,\"error\":\"watchdog\"}");
  }
}
