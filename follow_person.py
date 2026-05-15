from ultralytics import YOLO
from picamera2 import Picamera2
from gpiozero import DistanceSensor
import cv2
import serial
import time

# =========================
# ARDUINO SERIAL SETUP
# =========================
arduino = serial.Serial('/dev/ttyACM0', 9600, timeout=1)
time.sleep(3)

# =========================
# ULTRASONIC SENSOR SETUP
# =========================
sensor = DistanceSensor(echo=24, trigger=23, max_distance=3)

# =========================
# YOLO MODEL SETUP
# =========================
model = YOLO("yolov8n.pt")

# =========================
# CAMERA SETUP
# =========================
picam2 = Picamera2()
picam2.configure(
    picam2.create_preview_configuration(
        main={"size": (1280, 720), "format": "RGB888"}
    )
)
picam2.start()

# =========================
# DISTANCE THRESHOLDS CM
# =========================
VERY_CLOSE = 20
CLOSE = 60
GOOD = 100
FAR = 150

# =========================
# SPEED LEVELS
# =========================
SPEED_STOP = 0
SPEED_SLOW = 10
SPEED_MEDIUM = 15
SPEED_FAST = 20
SPEED_MAX = 25

MIN_SPEED = 0
MAX_SPEED = 25

# =========================
# PID VALUES
# =========================
Kp = 0.15
Ki = 0.0
Kd = 0.03

previous_error = 0
integral = 0
last_time = time.time()

# =========================
# SERIAL COMMAND CONTROL
# =========================
last_command = ""
last_send_time = 0
send_interval = 0.12


def fuzzy_speed(distance):
    """
    Chooses base motor speed depending on distance from person.
    """
    if distance <= VERY_CLOSE:
        return SPEED_STOP
    elif distance <= CLOSE:
        return SPEED_SLOW
    elif distance <= GOOD:
        return SPEED_MEDIUM
    elif distance <= FAR:
        return SPEED_FAST
    else:
        return SPEED_MAX


print("PID + fuzzy follow started. Press ESC to stop.")

try:
    while True:
        # =========================
        # CAPTURE CAMERA FRAME
        # =========================
        frame = picam2.capture_array()
        frame = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)

        # =========================
        # READ DISTANCE SENSOR
        # =========================
        distance = sensor.distance * 100
        print("Distance:", round(distance, 1))

        # =========================
        # PERSON DETECTION + TRACKING
        # =========================
        results = model.track(
            frame,
            persist=True,
            classes=[0],
            conf=0.45
        )

        annotated_frame = results[0].plot()

        command = "STOP"
        direction = "NO PERSON"

        # =========================
        # IF PERSON IS DETECTED
        # =========================
        if results[0].boxes is not None and len(results[0].boxes) > 0:
            boxes = results[0].boxes

            largest_box = None
            largest_area = 0

            # Choose largest detected person
            for b in boxes:
                x1, y1, x2, y2 = map(int, b.xyxy[0])
                area = (x2 - x1) * (y2 - y1)

                if area > largest_area:
                    largest_area = area
                    largest_box = b

            if largest_box is not None:
                x1, y1, x2, y2 = map(int, largest_box.xyxy[0])

                # =========================
                # CALCULATE POSITION ERROR
                # =========================
                person_center_x = (x1 + x2) // 2
                frame_center_x = frame.shape[1] // 2

                error = person_center_x - frame_center_x

                # =========================
                # PID CALCULATION
                # =========================
                now = time.time()
                dt = now - last_time

                if dt <= 0:
                    dt = 0.01

                integral += error * dt
                integral = max(-1000, min(1000, integral))

                derivative = (error - previous_error) / dt

                correction = (
                    (Kp * error) +
                    (Ki * integral) +
                    (Kd * derivative)
                )

                previous_error = error
                last_time = now

                # =========================
                # FUZZY DISTANCE SPEED
                # =========================
                base_speed = fuzzy_speed(distance)

                if base_speed == 0:
                    command = "STOP"
                    direction = "TOO CLOSE"

                else:
                    # =========================
                    # DIFFERENTIAL DRIVE CONTROL
                    # =========================
                    left_speed = base_speed + correction
                    right_speed = base_speed - correction

                    left_speed = int(
                        max(MIN_SPEED, min(MAX_SPEED, left_speed))
                    )

                    right_speed = int(
                        max(MIN_SPEED, min(MAX_SPEED, right_speed))
                    )

                    command = f"MOTOR:{left_speed},{right_speed}"

                    if abs(error) < 50:
                        direction = "CENTER"

                    elif error < 0:
                        direction = "LEFT"

                    else:
                        direction = "RIGHT"

                # =========================
                # DISPLAY TEXT ON FRAME
                # =========================
                cv2.putText(
                    annotated_frame,
                    f"Direction: {direction}",
                    (30, 50),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.8,
                    (0, 255, 0),
                    2
                )

                cv2.putText(
                    annotated_frame,
                    f"Error: {error}",
                    (30, 85),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.8,
                    (255, 255, 255),
                    2
                )

        # =========================
        # ALWAYS DISPLAY DISTANCE + COMMAND
        # =========================
        cv2.putText(
            annotated_frame,
            f"Distance: {distance:.1f} cm",
            (30, 120),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (0, 255, 255),
            2
        )

        cv2.putText(
            annotated_frame,
            f"Command: {command}",
            (30, 155),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (255, 0, 0),
            2
        )

        # =========================
        # SEND COMMAND TO ARDUINO
        # =========================
        now = time.time()

        if command != last_command or now - last_send_time > send_interval:
            arduino.write((command + "\n").encode())
            arduino.flush()

            print(command)

            last_command = command
            last_send_time = now

        # =========================
        # SHOW VIDEO WINDOW
        # =========================
        display_frame = cv2.resize(annotated_frame, (960, 540))

        cv2.imshow(
            "SMART TROLLEY PID FUZZY FOLLOW",
            display_frame
        )

        # ESC key stops program
        if cv2.waitKey(1) == 27:
            break

finally:
    # =========================
    # CLEANUP
    # =========================
    arduino.write(b"STOP\n")
    arduino.close()

    picam2.stop()
    cv2.destroyAllWindows()

    print("Stopped.")