#include <Arduino.h>
#include <ArduinoJson.h>
#include <ESP32Servo.h>

// VALE firmware protocol v2 / release 0.6.0.
// Confirm every pin, neutral, inversion and limit on an unloaded bench mechanism.
constexpr int PROTOCOL_VERSION = 2;
constexpr const char *FIRMWARE_VERSION = "0.6.0";
constexpr int PAN_PIN = 18;
constexpr int TILT_PIN = 19;
constexpr float PAN_MIN = 55.0f;
constexpr float PAN_MAX = 125.0f;
constexpr float TILT_MIN = 65.0f;
constexpr float TILT_MAX = 115.0f;
constexpr float PAN_NEUTRAL = 90.0f;
constexpr float TILT_NEUTRAL = 90.0f;
constexpr bool PAN_INVERTED = false;
constexpr bool TILT_INVERTED = false;
constexpr unsigned long WATCHDOG_MS = 750;

Servo panServo;
Servo tiltServo;
unsigned long lastHeartbeatAt = 0;
unsigned long lastSequence = 0;
bool sequenceInitialized = false;
bool motionEnabled = false;
bool estopLatched = false;

float clampAngle(float value, float minimum, float maximum) {
  return max(minimum, min(maximum, value));
}

float applyInversion(float value, float neutral, bool inverted) {
  return inverted ? neutral - (value - neutral) : value;
}

void moveSafe() {
  panServo.write(static_cast<int>(PAN_NEUTRAL));
  tiltServo.write(static_cast<int>(TILT_NEUTRAL));
}

bool acceptSequence(JsonDocument &document) {
  if (!document["seq"].is<unsigned long>()) {
    return false;
  }
  const unsigned long sequence = document["seq"].as<unsigned long>();
  if (sequenceInitialized && sequence <= lastSequence) {
    return false;
  }
  sequenceInitialized = true;
  lastSequence = sequence;
  return true;
}

void writeStatus(bool ok = true, const char *error = nullptr) {
  JsonDocument response;
  response["ok"] = ok;
  if (error != nullptr) response["error"] = error;
  response["protocol"] = PROTOCOL_VERSION;
  response["firmware"] = FIRMWARE_VERSION;
  response["watchdog_ms"] = WATCHDOG_MS;
  response["motion_enabled"] = motionEnabled;
  response["estop_latched"] = estopLatched;
  response["last_seq"] = lastSequence;
  response["pan_min"] = PAN_MIN;
  response["pan_max"] = PAN_MAX;
  response["pan_neutral"] = PAN_NEUTRAL;
  response["pan_inverted"] = PAN_INVERTED;
  response["tilt_min"] = TILT_MIN;
  response["tilt_max"] = TILT_MAX;
  response["tilt_neutral"] = TILT_NEUTRAL;
  response["tilt_inverted"] = TILT_INVERTED;
  serializeJson(response, Serial);
  Serial.println();
}

void handleLine(const String &line) {
  JsonDocument document;
  const DeserializationError error = deserializeJson(document, line);
  if (error) {
    writeStatus(false, "invalid_json");
    return;
  }

  const char *command = document["cmd"] | "";
  if (strcmp(command, "hello") == 0) {
    sequenceInitialized = false;
    lastSequence = 0;
    writeStatus(document["protocol"] == PROTOCOL_VERSION,
                document["protocol"] == PROTOCOL_VERSION ? nullptr : "incompatible_protocol");
    return;
  }
  if (!acceptSequence(document)) {
    writeStatus(false, "stale_or_missing_sequence");
    return;
  }

  if (strcmp(command, "status") == 0) {
    writeStatus();
    return;
  }
  if (strcmp(command, "heartbeat") == 0) {
    lastHeartbeatAt = millis();
    writeStatus();
    return;
  }
  if (strcmp(command, "estop") == 0) {
    estopLatched = true;
    motionEnabled = false;
    moveSafe();
    writeStatus();
    return;
  }
  if (strcmp(command, "reset_estop") == 0) {
    estopLatched = false;
    motionEnabled = false;
    moveSafe();
    writeStatus();
    return;
  }
  if (strcmp(command, "disable") == 0) {
    motionEnabled = false;
    moveSafe();
    writeStatus();
    return;
  }
  if (strcmp(command, "enable") == 0) {
    if (estopLatched) {
      writeStatus(false, "estop_latched");
      return;
    }
    motionEnabled = true;
    lastHeartbeatAt = millis();
    writeStatus();
    return;
  }
  if (strcmp(command, "pose") == 0) {
    if (estopLatched) {
      writeStatus(false, "estop_latched");
      return;
    }
    if (!motionEnabled) {
      writeStatus(false, "motion_disabled");
      return;
    }
    float pan = document["pan"] | PAN_NEUTRAL;
    float tilt = document["tilt"] | TILT_NEUTRAL;
    pan = clampAngle(applyInversion(pan, PAN_NEUTRAL, PAN_INVERTED), PAN_MIN, PAN_MAX);
    tilt = clampAngle(
        applyInversion(tilt, TILT_NEUTRAL, TILT_INVERTED), TILT_MIN, TILT_MAX);
    panServo.write(static_cast<int>(pan));
    tiltServo.write(static_cast<int>(tilt));
    lastHeartbeatAt = millis();
    writeStatus();
    return;
  }
  writeStatus(false, "unknown_command");
}

void setup() {
  Serial.begin(115200);
  panServo.setPeriodHertz(50);
  tiltServo.setPeriodHertz(50);
  panServo.attach(PAN_PIN, 500, 2400);
  tiltServo.attach(TILT_PIN, 500, 2400);
  moveSafe();
  lastHeartbeatAt = millis();
}

void loop() {
  if (Serial.available()) {
    const String line = Serial.readStringUntil('\n');
    handleLine(line);
  }
  if (motionEnabled && millis() - lastHeartbeatAt > WATCHDOG_MS) {
    motionEnabled = false;
    moveSafe();
    writeStatus(false, "watchdog");
  }
}
