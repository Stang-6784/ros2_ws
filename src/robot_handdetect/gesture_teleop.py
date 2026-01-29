import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
import cv2
import mediapipe as mp

class GestureControlNode(Node):
    def __init__(self):
        super().__init__('gesture_teleop')
        
        # Publisher ส่งไปยัง topic 'cmd_vel' ที่ ESP32 รอรับอยู่
        self.publisher_ = self.create_publisher(Twist, 'cmd_vel', 10)
        
        # ตั้งค่า Mediapipe สำหรับจับมือ
        self.mp_hands = mp.solutions.hands
        self.hands = self.mp_hands.Hands(
            max_num_hands=1,
            min_detection_confidence=0.7,
            min_tracking_confidence=0.5
        )
        self.mp_draw = mp.solutions.drawing_utils
        
        # เปิดกล้อง Webcam
        self.cap = cv2.VideoCapture(0)
        
        # สร้าง Timer เพื่อวนลูปประมวลผล (10Hz)
        self.timer = self.create_timer(0.1, self.timer_callback)
        
        self.get_logger().info("Gesture Control Started: Show Hand to control!")

    def count_fingers(self, hand_landmarks):
        # รหัสจุดของปลายนิ้ว: 4=โป้ง, 8=ชี้, 12=กลาง, 16=นาง, 20=ก้อย
        tip_ids = [4, 8, 12, 16, 20]
        fingers = []

        # ตรวจสอบนิ้วโป้ง (Logic จะต่างจากนิ้วอื่นเล็กน้อย ขึ้นอยู่กับมือซ้าย/ขวา)
        # อันนี้เช็คแบบง่าย: ถ้าค่า x ของปลาย อยู่ไกลกว่าข้อต่อ แสดงว่ากางออก
        if hand_landmarks.landmark[tip_ids[0]].x < hand_landmarks.landmark[tip_ids[0] - 1].x:
            fingers.append(1) # กาง
        else:
            fingers.append(0) # หุบ

        # ตรวจสอบ 4 นิ้วที่เหลือ (ชี้, กลาง, นาง, ก้อย)
        # ถ้าค่า Y ของปลายนิ้ว น้อยกว่า (อยู่สูงกว่า) ข้อต่อ แสดงว่ากางออก
        for id in range(1, 5):
            if hand_landmarks.landmark[tip_ids[id]].y < hand_landmarks.landmark[tip_ids[id] - 2].y:
                fingers.append(1)
            else:
                fingers.append(0)

        return fingers.count(1)

    def timer_callback(self):
        ret, frame = self.cap.read()
        if not ret:
            return

        # กลับด้านภาพซ้ายขวา และแปลงสี
        frame = cv2.flip(frame, 1)
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        
        results = self.hands.process(rgb_frame)
        
        twist = Twist()
        status_text = "STOP"

        if results.multi_hand_landmarks:
            for hand_landmarks in results.multi_hand_landmarks:
                self.mp_draw.draw_landmarks(frame, hand_landmarks, self.mp_hands.HAND_CONNECTIONS)
                
                # นับจำนวนนิ้วที่กางออก
                finger_count = self.count_fingers(hand_landmarks)
                
                # ================= LOGIC การควบคุม =================
                
                if finger_count == 0: 
                    # กำมือ (0 นิ้ว) -> หยุด
                    twist.linear.x = 0.0
                    twist.angular.z = 0.0
                    status_text = "FIST: STOP"
                    
                elif finger_count == 1:
                    # ชู 1 นิ้ว (นิ้วชี้) -> เดินหน้า
                    twist.linear.x = 0.0  # ความเร็วเดินหน้า (เมตร/วินาที)
                    twist.angular.z = 0.5
                    status_text = "1 FINGER: FORWARD"
                    
                elif finger_count == 2:
                    # ชู 2 นิ้ว (สู้ๆ) -> ถอยหลัง
                    twist.linear.x = -0.5
                    twist.angular.z = 0.0
                    status_text = "2 FINGERS: BACKWARD"

                elif finger_count == 3:
                    # ชู 3 นิ้ว -> เลี้ยวซ้าย
                    twist.linear.x = 0.0
                    twist.angular.z = 0.5
                    status_text = "3 FINGERS: TURN LEFT"

                elif finger_count == 4:
                    # ชู 4 นิ้ว -> เลี้ยวขวา
                    twist.linear.x = 0.0
                    twist.angular.z = -0.5
                    status_text = "4 FINGERS: TURN RIGHT"
                
                elif finger_count == 5:
                    # แบมือ (5 นิ้ว) -> หมุนรอบตัว
                    twist.linear.x = 0.0
                    twist.angular.z = 0.5
                    status_text = "OPEN HAND: ROTATE"
                    
                else:
                    # กรณีอื่นๆ ให้หยุดเพื่อความปลอดภัย
                    twist.linear.x = 0.0
                    twist.angular.z = 0.0
                    status_text = f"Fingers: {finger_count} (Stop)"

        # ส่งคำสั่งไปที่ Robot
        self.publisher_.publish(twist)
        
        # แสดงผลบนหน้าจอ
        cv2.putText(frame, status_text, (10, 50), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
        cv2.imshow("Robot Gesture Control", frame)
        cv2.waitKey(1)

def main(args=None):
    rclpy.init(args=args)
    node = GestureControlNode()
    rclpy.spin(node)
    node.cap.release()
    cv2.destroyAllWindows()
    rclpy.shutdown()

if __name__ == '__main__':
    main()