import sys
if sys.prefix == '/usr':
    sys.real_prefix = sys.prefix
    sys.prefix = sys.exec_prefix = '/home/stang/ros2_ws/src/src/firmware/dev_ws/install/ament_index_python'
