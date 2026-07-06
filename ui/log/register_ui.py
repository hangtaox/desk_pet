import sys
from PyQt5.QtWidgets import (QApplication, QWidget, QLabel, QLineEdit, 
                             QPushButton, QVBoxLayout, QHBoxLayout, QMessageBox)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont, QIcon


class RegisterWindow (QWidget):

    def __init__(self):
        super().__init__()
        self.init_ui()

    def init_ui(self):
        self.setStyleSheet("""
        Qwidget{
            background-color: #f0f0f0;
            font-family: "楷体";
        }
        QLabel {
            color: #333;
            font-family: "楷体";
        }
        QLineEdit {
            padding: 8px;
            border: 1px solid #ccc;
            border-radius: 3px;
            min-width: 200px;
            font-size: 14px;
            font-family: "楷体";
        }
        QLineEdit:focus {
            border: 1px solid #4CAF50;
        }
        QPushButton {
            background-color: #4CAF50;
            color: white;
            border: none;
            padding: 10px 20px;
            border-radius: 4px;
            font-size: 18px;
            font-weight: bold;
            min-width: 150px;

            font-family: "楷体";
        }
        QPushButton:hover {
            background-color: #45a049;
        }
        QPushButton:pressed {
            background-color: #3d8b40;
        }
        
    """)
        self.setWindowTitle("登入界面")
        self.setGeometry(300,300,400,230)

        self.title_label = QLabel("欢迎注册")
        self.title_label.setFont(QFont("楷体",16,QFont.Bold))
        self.title_label.setAlignment(Qt.AlignCenter)

        self.username_label = QLabel("用户名：")
        self.username_label.setFont(QFont("楷体",10,QFont.Bold))
        self.username_label.setFixedWidth(60)
        self.username_input = QLineEdit()
        self.username_input.setPlaceholderText("请输入用户名")

        self.password_label = QLabel("密码：")
        self.password_label.setFont(QFont("楷体",10,QFont.Bold))
        self.password_label.setFixedWidth(60)
        self.password_input = QLineEdit()
        self.password_input.setPlaceholderText("请输入密码")


        self.email_label = QLabel("邮箱：")
        self.email_label.setFont(QFont("楷体",10,QFont.Bold))
        self.email_label.setFixedWidth(60)
        self.email_input = QLineEdit()
        self.email_input.setPlaceholderText("请输入邮箱")


        self.register_button = QPushButton("注册")
        self.back_button = QPushButton("返回登录")

        self.main_layout = QVBoxLayout()
        self.main_layout.addWidget(self.title_label)
        self.main_layout.addSpacing(10)

        self.username_layout = QHBoxLayout()
        self.username_layout.addStretch() 
        self.username_layout.addWidget(self.username_label)
        self.username_layout.addWidget(self.username_input)
        self.username_layout.addStretch() 
        self.main_layout.addLayout(self.username_layout)
        self.main_layout.addSpacing(10)
        
        self.password_layout = QHBoxLayout()
        self.password_layout.addStretch()
        self.password_layout.addWidget(self.password_label)
        self.password_layout.addWidget(self.password_input)
        self.password_layout.addStretch()
        self.main_layout.addLayout(self.password_layout)
        self.main_layout.addSpacing(10)
        
        self.email_layout = QHBoxLayout()
        self.email_layout.addStretch()
        self.email_layout.addWidget(self.email_label)
        self.email_layout.addWidget(self.email_input)
        self.email_layout.addStretch()
        self.main_layout.addLayout(self.email_layout)
        self.main_layout.addSpacing(20)

        self.button_layout = QHBoxLayout()
        self.button_layout.addStretch()
        self.button_layout.addWidget(self.back_button)
        self.button_layout.addWidget(self.register_button)
        self.button_layout.addStretch()
        self.main_layout.addLayout(self.button_layout)

        self.main_layout.addStretch()

        self.setLayout(self.main_layout)

if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = RegisterWindow()
    window.show()
    sys.exit(app.exec())

