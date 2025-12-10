from setuptools import find_packages, setup

package_name = 'mmi_project'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools', 'deepface'],
    zip_safe=True,
    maintainer='gagyi-lori',
    maintainer_email='gagyi-lori@todo.todo',
    description='TODO: Package description',
    license='TODO: License declaration',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'publisher = mmi_project.publisher:main',
            'subscriber = mmi_project.subscriber:main',
            'arduino_publisher = mmi_project.arduino_publisher:main',
            'emotion_recognition = mmi_project.emotion_recognition:main',
            'happy_sound = mmi_project.sound_on_happy:main',
            'command_game = mmi_project.command_game:main',
        ],
    },
)
