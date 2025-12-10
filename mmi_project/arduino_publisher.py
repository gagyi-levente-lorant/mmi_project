import random
import rclpy
from rclpy.node import Node
from std_msgs.msg import Int32, String
import serial
import serial.serialutil
import os


class SerialEncoderNode(Node):
    def __init__(self):
        super().__init__('serial_encoder_node')

        # Parameters (you can also declare/get as ROS2 params)
        port = '/dev/ttyACM1'      # adjust as needed, e.g. /dev/ttyUSB0
        baudrate = 9600            # must match Serial.begin(9600) on Arduino
        timeout_s = 0.1            # serial read timeout

        try:
            self.ser = serial.Serial(port, baudrate=baudrate, timeout=timeout_s)
            self.get_logger().info(f'Opened serial port {port} at {baudrate} baud')
        except serial.serialutil.SerialException as e:
            self.get_logger().error(f'Failed to open serial port {port}: {e}')
            raise

        self.publisher_ = self.create_publisher(Int32, 'encoder_count', 10)
        # Publish non-integer / raw serial lines here
        self.raw_pub = self.create_publisher(String, 'arduino_raw', 10)

        # Use a timer to poll the serial port regularly
        self.timer = self.create_timer(0.01, self.read_and_publish)  # 100 Hz
        
        self.current = 0
        self.goal = random.randint(-50, 50)

    def read_and_publish(self):
        try:
            line = self.ser.readline().decode('utf-8', errors='ignore').strip()
        except serial.serialutil.SerialException as e:
            self.get_logger().error(f'Serial read error: {e}')
            return

        if not line:
            return  # no data this cycle

        try:
            value = int(line)
        except ValueError:
            # Non-integer line from Arduino: publish as raw string on `arduino_raw`
            msg = String()
            msg.data = line
            self.raw_pub.publish(msg)
            return

        msg = Int32()
        msg.data = value
        self.publisher_.publish(msg)
        # self.current -= value
        # os.system('cls' if os.name == 'nt' else 'clear')
        # if self.current == self.goal:
        #     self.goal = random.randint(-50, 50)
        #     print('Goal reached! New goal set to:', self.goal)
        # else:
        #     print(f'Goal: {self.goal}')
        # print(f'Cuurent: {self.current}')
        # print(f'Direction: {value}')
        # Optional debug:
        # self.get_logger().info(f'Published encoder_count: {value}')


def main(args=None):
    rclpy.init(args=args)
    node = SerialEncoderNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if hasattr(node, 'ser') and node.ser.is_open:
            node.ser.close()
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()