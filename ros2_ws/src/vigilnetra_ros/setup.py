import os
from glob import glob
from setuptools import setup

package_name = 'vigilnetra_ros'

setup(
    name=package_name,
    version='1.0.0',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.py')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='A Rahhul Nandhan',
    maintainer_email='rahhul@vigilnetra.ai',
    description='Production ROS2 Package for VigilNetra AI Automotive Black Box',
    license='Apache-2.0',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'camera_node = vigilnetra_ros.camera_node:main',
            'sensor_node = vigilnetra_ros.sensor_node:main',
            'gps_node = vigilnetra_ros.gps_node:main',
            'gsm_node = vigilnetra_ros.gsm_node:main',
            'ai_node = vigilnetra_ros.ai_node:main',
            'cloud_node = vigilnetra_ros.cloud_node:main',
            'dashboard_node = vigilnetra_ros.dashboard_node:main',
            'telemetry_node = vigilnetra_ros.telemetry_node:main',
        ],
    },
)
