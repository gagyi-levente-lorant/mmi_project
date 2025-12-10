import rclpy
from rclpy.node import Node
from std_msgs.msg import String, Int32
import random
import serial
import serial.serialutil
import time


class CommandGameNode(Node):
    """Listens for commands on `arduino_raw` and inputs from `emotion` and `encoder_count`.
    Behavior:
    - If it receives `make happy` or `make sad` on `arduino_raw`, it will wait for the next
        message on `/emotion` and, if the emotion matches the requested one, write `correct\n`
        to the Arduino serial port.
    - If it receives `make number`, it will wait for the next `/encoder_count` integer and
        compare it to a random threshold (1..254) using a randomly chosen comparator; if the
        test passes it writes `correct\n` to serial.
    """

    def __init__(self):
        super().__init__('command_game_node')

        self.declare_parameter('min_threshold', 1)
        self.declare_parameter('max_threshold', 254)
        self.declare_parameter('serial_port', '/dev/ttyACM1')
        self.declare_parameter('serial_baud', 9600)

        self.min_t = int(self.get_parameter('min_threshold').value)
        self.max_t = int(self.get_parameter('max_threshold').value)
        self.serial_port = str(self.get_parameter('serial_port').value)
        self.serial_baud = int(self.get_parameter('serial_baud').value)

        # State
        self.awaiting_number = False
        self.last_command = None
        self.current_threshold = None
        self.current_comparator = None  # '>' or '<'

        # Subscriptions
        self.raw_sub = self.create_subscription(String, 'arduino_raw', self.cb_raw, 10)
        self.emotion_sub = self.create_subscription(String, 'emotion', self.cb_emotion, 10)
        self.num_sub = self.create_subscription(Int32, 'encoder_count', self.cb_num, 10)

        # Open serial connection to Arduino so this node can write directly
        try:
            self.ser = serial.Serial(self.serial_port, baudrate=self.serial_baud, timeout=0.1)
            self.get_logger().info(f'CommandGameNode connected to Arduino on {self.serial_port} at {self.serial_baud}')
        except serial.serialutil.SerialException as e:
            self.get_logger().warn(f'CommandGameNode failed to open serial {self.serial_port}: {e}; will continue without serial')
            self.ser = None

        self.get_logger().info('CommandGameNode ready')

    def cb_raw(self, msg: String):
        text = (msg.data or '').strip().lower()
        if text in ('make happy', 'make sad'):
            # set mode to wait for emotion
            self.last_command = text
            self.mode = 'emotion'
            self.get_logger().info(f'Received command "{text}"; waiting for next /emotion message')
        elif text == 'make number':
            # set mode to wait for next numeric encoder_count
            self.last_command = text
            self.mode = 'number'
            # choose threshold and comparator now
            self.current_threshold = random.randint(self.min_t, self.max_t)
            self.current_comparator = random.choice(('>', '<'))
            self.get_logger().info(f'Received command "{text}"; will test next number {self.current_comparator} {self.current_threshold}')
        else:
            # ignore other raw lines
            return

    def cb_num(self, msg: Int32):
        # only act if we're in number mode
        if getattr(self, 'mode', None) != 'number':
            return

        value = int(msg.data)
        ok = False
        if self.current_comparator == '>':
            ok = (value > self.current_threshold)
        else:
            ok = (value < self.current_threshold)

        if ok:
            sent = False
            if self.ser is not None and getattr(self.ser, 'is_open', False):
                try:
                    self.ser.write(('correct\n').encode('utf-8'))
                    sent = True
                except serial.serialutil.SerialException as e:
                    self.get_logger().error(f'Failed to write to serial: {e}')

            if sent:
                self.get_logger().info(f'Value {value} {self.current_comparator} {self.current_threshold}: wrote "correct" to serial')
            else:
                self.get_logger().info(f'Value {value} {self.current_comparator} {self.current_threshold}: (no serial) would send "correct"')
            
            # reset mode after successful match
            self.mode = None
            self.last_command = None
            self.current_threshold = None
            self.current_comparator = None
        else:
            self.get_logger().info(f'Value {value} NOT {self.current_comparator} {self.current_threshold}: waiting for correct value')

    def cb_emotion(self, msg: String):
        # only act if we're in emotion mode
        if getattr(self, 'mode', None) != 'emotion':
            return

        emo = (msg.data or '').strip().lower()
        # expected command is 'make happy' or 'make sad'
        target = None
        if self.last_command == 'make happy':
            target = 'happy'
        elif self.last_command == 'make sad':
            target = 'sad'

        if target is None:
            # nothing to do
            return

        if emo == target:
            sent = False
            if self.ser is not None and getattr(self.ser, 'is_open', False):
                try:
                    self.ser.write(('correct\n').encode('utf-8'))
                    sent = True
                except serial.serialutil.SerialException as e:
                    self.get_logger().error(f'Failed to write to serial: {e}')

            if sent:
                self.get_logger().info(f'Emotion {emo} matches target {target}: wrote "correct" to serial')
            else:
                self.get_logger().info(f'Emotion {emo} matches target {target}: (no serial) would send "correct"')
            
            # reset after successful match
            self.mode = None
            self.last_command = None
        else:
            self.get_logger().info(f'Emotion {emo} does not match target {target}: waiting for correct emotion')

    def destroy_node(self):
        # close serial if open
        try:
            if hasattr(self, 'ser') and self.ser is not None and getattr(self.ser, 'is_open', False):
                self.ser.close()
        except Exception:
            pass
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = CommandGameNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
