String command = "";

// BACK L298N
int BL_EN  = 3;
int BL_IN1 = 2;
int BL_IN2 = 4;--

int BR_EN  = 5;
int BR_IN1 = 7;
int BR_IN2 = 8;

// FRONT L298N - corrected mapping
int FL_EN  = 9;
int FL_IN1 = 12;
int FL_IN2 = 13;

int FR_EN  = 6;
int FR_IN1 = 10;
int FR_IN2 = 11;

void setup() {
  Serial.begin(9600);
  Serial.setTimeout(20);

  pinMode(BL_EN, OUTPUT);
  pinMode(BL_IN1, OUTPUT);
  pinMode(BL_IN2, OUTPUT);

  pinMode(BR_EN, OUTPUT);
  pinMode(BR_IN1, OUTPUT);
  pinMode(BR_IN2, OUTPUT);

  pinMode(FL_EN, OUTPUT);
  pinMode(FL_IN1, OUTPUT);
  pinMode(FL_IN2, OUTPUT);

  pinMode(FR_EN, OUTPUT);
  pinMode(FR_IN1, OUTPUT);
  pinMode(FR_IN2, OUTPUT);

  stopMotors();
  Serial.println("READY");
}

void loop() {
  if (Serial.available()) {
    command = Serial.readStringUntil('\n');
    command.trim();

    if (command == "STOP") {
      stopMotors();
    }
    else if (command.startsWith("MOTOR:")) {
      parseMotorCommand(command);
    }
  }
}

void parseMotorCommand(String cmd) {
  cmd.replace("MOTOR:", "");

  int commaIndex = cmd.indexOf(',');
  if (commaIndex == -1) return;

  int leftSpeed = cmd.substring(0, commaIndex).toInt();
  int rightSpeed = cmd.substring(commaIndex + 1).toInt();

  leftSpeed = constrain(leftSpeed, -255, 255);
  rightSpeed = constrain(rightSpeed, -255, 255);

  setLeftSide(leftSpeed);
  setRightSide(rightSpeed);
}

void setLeftSide(int speedValue) {
  bool forwardDir = speedValue >= 0;
  int pwm = abs(speedValue);

  setMotor(BL_EN, BL_IN1, BL_IN2, pwm, forwardDir);
  setMotor(FL_EN, FL_IN1, FL_IN2, pwm, forwardDir);
}

void setRightSide(int speedValue) {
  bool forwardDir = speedValue >= 0;
  int pwm = abs(speedValue);

  setMotor(BR_EN, BR_IN1, BR_IN2, pwm, forwardDir);
  setMotor(FR_EN, FR_IN1, FR_IN2, pwm, forwardDir);
}

void setMotor(int en, int in1, int in2, int speedValue, bool forwardDir) {
  speedValue = constrain(speedValue, 0, 255);

  if (speedValue == 0) {
    digitalWrite(in1, LOW);
    digitalWrite(in2, LOW);
    analogWrite(en, 0);
    return;
  }

  if (forwardDir) {
    digitalWrite(in1, HIGH);
    digitalWrite(in2, LOW);
  } else {
    digitalWrite(in1, LOW);
    digitalWrite(in2, HIGH);
  }

  analogWrite(en, speedValue);
}

void stopMotors() {
  setLeftSide(0);
  setRightSide(0);
}