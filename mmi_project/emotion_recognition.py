import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from sensor_msgs.msg import Image
from cv_bridge import CvBridge
import cv2
import serial
import serial.serialutil
import time

from deepface import DeepFace  # new

EMOTION_MAP = {
    'happy': 'happy',
    'sad': 'sad',
    'neutral': 'neutral'
}

class EmotionNode(Node):
    def __init__(self):
        super().__init__('emotion_node')
        self.bridge = CvBridge()
        self.cap = cv2.VideoCapture(0)

        # Optional: Haar cascade just for drawing boxes (DeepFace can detect itself)
        self.face_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        )

        self.emotion_pub = self.create_publisher(String, 'emotion', 10)
        self.image_pub = self.create_publisher(Image, 'emotion_image', 10)

        # Setup serial connection to Arduino
        port = '/dev/ttyACM1'      # adjust as needed, e.g. /dev/ttyUSB0
        baudrate = 9600            # must match Serial.begin(9600) on Arduino
        try:
            self.ser = serial.Serial(port, baudrate=baudrate, timeout=0.1)
            self.get_logger().info(f'Connected to Arduino on {port} at {baudrate} baud')
        except serial.serialutil.SerialException as e:
            self.get_logger().warn(f'Failed to open serial port {port}: {e}. Continuing without Arduino.')
            self.ser = None

        # Parameters to control switching/hysteresis
        self.declare_parameter('switch_seconds', 0.8)
        self.declare_parameter('hold_seconds', 1.0)
        self.switch_seconds = float(self.get_parameter('switch_seconds').value)
        self.hold_seconds = float(self.get_parameter('hold_seconds').value)

        # State used to debounce/filter rapid changes
        self.last_detected = 'neutral'      # last immediate detection from DeepFace
        self.last_detected_start = time.time()
        self.current_emotion = 'neutral'    # emotion currently being published
        self.hold_until = 0.0               # timestamp until which current_emotion is forced

        # 10–15 Hz is usually enough; DeepFace is heavier than a small CNN
        self.timer = self.create_timer(0.1, self.timer_callback)

    def timer_callback(self):
        ret, frame = self.cap.read()
        if not ret:
            self.get_logger().warn('Failed to read frame from camera')
            return

        # immediate detection
        detected = 'neutral'

        try:
            # DeepFace expects BGR/RGB image; actions=['emotion'] limits work
            analysis = DeepFace.analyze(
                frame,
                actions=['emotion'],
                enforce_detection=False  # avoid crashing when no face detected
            )

            # DeepFace may return a dict or list; handle both
            if isinstance(analysis, list):
                analysis = analysis[0]

            dominant = analysis.get('dominant_emotion', 'neutral')
            detected = EMOTION_MAP.get(dominant, 'neutral')

        except Exception as e:
            self.get_logger().warn(f'DeepFace error: {e}')
            detected = 'neutral'

        # debounce / hysteresis logic to avoid flicker:
        now = time.time()
        if detected == self.last_detected:
            elapsed = now - self.last_detected_start
        else:
            # new immediate detection — start counting
            self.last_detected = detected
            self.last_detected_start = now
            elapsed = 0.0

        # If we are still within a hold period, keep publishing the current_emotion
        if now < self.hold_until:
            publish_emotion = self.current_emotion
        else:
            # If the same detection persisted longer than threshold, switch
            if elapsed >= self.switch_seconds and detected != self.current_emotion:
                self.current_emotion = detected
                self.hold_until = now + self.hold_seconds
            publish_emotion = self.current_emotion

        # Draw face box (optional – purely cosmetic)
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = self.face_cascade.detectMultiScale(gray, 1.3, 5)
        for (x, y, w, h) in faces:
            cv2.rectangle(frame, (x, y), (x + w, y + h), (255, 0, 0), 2)
            cv2.putText(frame, publish_emotion, (x, y - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 0), 2)
            break  # annotate first face only

        msg = String()
        msg.data = publish_emotion
        self.emotion_pub.publish(msg)

        # Send emotion to Arduino
        if self.ser is not None:
            try:
                self.ser.write(f'{publish_emotion}\n'.encode('utf-8'))
            except serial.serialutil.SerialException as e:
                self.get_logger().warn(f'Serial write error: {e}')

        img_msg = self.bridge.cv2_to_imgmsg(frame, encoding='bgr8')
        self.image_pub.publish(img_msg)

        cv2.imshow('Emotion (DeepFace)', frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            rclpy.shutdown()

    def destroy_node(self):
        if self.cap.isOpened():
            self.cap.release()
        cv2.destroyAllWindows()
        if self.ser is not None and self.ser.is_open:
            self.ser.close()
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = EmotionNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
