#!/usr/bin/env python3
import os
import threading

import rospy
from sensor_msgs.msg import Image
from std_msgs.msg import String, Float32MultiArray
from cv_bridge import CvBridge

import torch
import torch.nn as nn
from torchvision import models, transforms
import cv2
import numpy as np


# ---------- модель: такая же, как в train_classifier.ipynb ----------
def create_model(num_classes: int) -> nn.Module:
    model = models.resnet18(weights=models.ResNet18_Weights.IMAGENET1K_V1)
    in_features = model.fc.in_features
    model.fc = nn.Linear(in_features, num_classes)
    return model


# ---------- класс ROS-ноды ----------
class ShapeClassifierNode:
    def __init__(self):
        self.bridge = CvBridge()
        self.lock = threading.Lock()

        # параметры
        model_dir = rospy.get_param("~model_dir", "/home/user/models")
        model_name = rospy.get_param("~model_name", "shape_classifier_v2_ft")
        self.device_str = rospy.get_param("~device", "cpu")
        image_topic = rospy.get_param("~image_topic", "/camera/color/image_raw")
        self.conf_threshold = rospy.get_param("~conf_threshold", 0.0)

        self.device = torch.device(self.device_str)
        model_path = os.path.join(model_dir, model_name + ".pt")

        rospy.loginfo(f"[shape_classifier] loading model: {model_path}")
        if not os.path.isfile(model_path):
            rospy.logerr(f"[shape_classifier] model file not found: {model_path}")
            raise FileNotFoundError(model_path)

        checkpoint = torch.load(model_path, map_location=self.device)
        self.class_names = checkpoint["class_names"]
        num_classes = len(self.class_names)

        self.model = create_model(num_classes)
        self.model.load_state_dict(checkpoint["model_state_dict"])
        self.model.to(self.device)
        self.model.eval()

        rospy.loginfo(f"[shape_classifier] loaded model with classes: {self.class_names}")

        # те же нормализации, что при обучении
        self.transform = transforms.Compose([
            transforms.ToPILImage(),
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize(
                mean=[0.485, 0.456, 0.406],
                std=[0.229, 0.224, 0.225],
            ),
        ])

        # подписка / публикация
        self.sub = rospy.Subscriber(image_topic, Image, self.image_callback, queue_size=1)
        self.pub_label = rospy.Publisher("~label", String, queue_size=10)
        self.pub_probs = rospy.Publisher("~probs", Float32MultiArray, queue_size=10)

    # ---- инференс ----
    def predict(self, cv_img: np.ndarray):
        img_rgb = cv2.cvtColor(cv_img, cv2.COLOR_BGR2RGB)
        tensor = self.transform(img_rgb).unsqueeze(0).to(self.device)

        with self.lock:
            with torch.no_grad():
                logits = self.model(tensor)
                probs = torch.softmax(logits, dim=1).cpu().numpy()[0]

        idx = int(np.argmax(probs))
        conf = float(probs[idx])
        label = self.class_names[idx]
        return label, conf, probs

    # ---- callback ROS ----
    def image_callback(self, msg: Image):
        try:
            cv_img = self.bridge.imgmsg_to_cv2(msg, desired_encoding="bgr8")
        except Exception as e:
            rospy.logwarn(f"[shape_classifier] cv_bridge error: {e}")
            return

        label, conf, probs = self.predict(cv_img)

        if conf < self.conf_threshold:
            rospy.loginfo_throttle(1.0, f"[shape_classifier] low confidence {conf:.2f}, label={label}")

        # публикуем класс как строку, можно добавить уверенность
        out = String()
        out.data = f"{label}:{conf:.3f}"
        self.pub_label.publish(out)

        # публикуем полный вектор вероятностей
        arr = Float32MultiArray()
        arr.data = probs.tolist()
        self.pub_probs.publish(arr)


def main():
    rospy.init_node("shape_classifier_node")
    try:
        node = ShapeClassifierNode()
    except Exception as e:
        rospy.logerr(f"[shape_classifier] failed to start: {e}")
        return
    rospy.loginfo("[shape_classifier] node started")
    rospy.spin()


if __name__ == "__main__":
    main()

