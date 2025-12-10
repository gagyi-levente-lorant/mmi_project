import rclpy
from rclpy.node import Node
from std_msgs.msg import String
import subprocess
import shutil
import os


class HappySoundNode(Node):
    def __init__(self):
        super().__init__('happy_sound_node')

        # Parameters
        self.declare_parameter('sound_file', '/home/gagyi-lori/ROS2_projects/ros2_ws/src/mmi_project/sounds/Smiling.m4a')
        self.declare_parameter('sad_sound', '/home/gagyi-lori/ROS2_projects/ros2_ws/src/mmi_project/sounds/Sad.m4a')
        self.declare_parameter('player_cmd', '')

        self.sound_file = str(self.get_parameter('sound_file').value)
        self.sad_sound = str(self.get_parameter('sad_sound').value)
        self.player_cmd = str(self.get_parameter('player_cmd').value)

        # Determine player if not provided
        if not self.player_cmd:
            # prefer gst-play-1.0 (GStreamer - best codec support) then paplay then aplay
            if shutil.which('gst-play-1.0'):
                self.player_cmd = 'gst-play-1.0'
            elif shutil.which('paplay'):
                self.player_cmd = 'paplay'
            elif shutil.which('aplay'):
                self.player_cmd = 'aplay'
            else:
                self.player_cmd = ''

        if not self.sound_file:
            # try a common system sound as default
            candidates = [
                '/usr/share/sounds/freedesktop/stereo/complete.oga',
                '/usr/share/sounds/ubuntu/stereo/desktop-login.ogg',
                '/usr/share/sounds/alsa/Front_Center.wav',
            ]
            for c in candidates:
                if os.path.exists(c):
                    self.sound_file = c
                    break

        if not self.sound_file:
            self.get_logger().warn('No sound_file configured and no default found; node will not play audio.')
        elif not self.player_cmd:
            self.get_logger().warn('No audio player (paplay/aplay) found; node will not play audio.')
        else:
            self.get_logger().info(f'HappySoundNode will play {self.sound_file} using {self.player_cmd}')

        self.last_emotion = None

        # Subscribe to emotion topic
        self.sub = self.create_subscription(String, 'emotion', self.cb_emotion, 10)

    def cb_emotion(self, msg: String):
        emo = msg.data if msg is not None else ''
        if self.last_emotion is None:
            # first message, just record
            self.last_emotion = emo
            return

        # if changed to 'happy' from something else, play
        if emo == 'happy' and self.last_emotion != 'happy':
            self.play_sound(sound_file=self.sound_file)

        if emo == 'sad' and self.last_emotion != 'sad':
            self.play_sound(sound_file=self.sad_sound)
            
        self.last_emotion = emo

    def play_sound(self, sound_file):
        if not self.sound_file or not self.player_cmd:
            self.get_logger().warn('No sound configured or player missing; cannot play sound')
            return

        try:
            # Run player asynchronously so we don't block the callback
            subprocess.Popen([self.player_cmd, sound_file], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.get_logger().info('Played happy sound')
        except Exception as e:
            self.get_logger().error(f'Failed to play sound: {e}')


def main(args=None):
    rclpy.init(args=args)
    node = HappySoundNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
