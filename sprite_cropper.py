import sys
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QLabel, 
                             QVBoxLayout, QHBoxLayout, QPushButton, QFileDialog,
                             QSpinBox, QGroupBox, QMessageBox)
from PyQt5.QtCore import Qt, QRect, QPoint, pyqtSignal
from PyQt5.QtGui import QPixmap, QPainter, QPen, QColor, QImage


class ImageCanvas(QLabel):
    """图片画布，支持显示图片和拖动裁剪框"""
    
    crop_rect_changed = pyqtSignal(QRect)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.pixmap = None
        self.crop_rect = QRect(100, 100, 100, 100)
        self.dragging = False
        self.drag_start_pos = QPoint()
        self.drag_start_rect = QRect()
        
        self.setMinimumSize(400, 300)
        self.setAlignment(Qt.AlignCenter)
        self.setStyleSheet("background-color: #2d2d2d; border: 1px solid #555;")
        self.setMouseTracking(True)
    
    def set_pixmap(self, pixmap):
        self.pixmap = pixmap
        if pixmap:
            # 初始化裁剪框在图片中心
            w, h = pixmap.width(), pixmap.height()
            self.crop_rect = QRect(w//4, h//4, w//2, h//2)
            self.crop_rect_changed.emit(self.crop_rect)
        self.update()
    
    def set_crop_rect(self, rect):
        self.crop_rect = rect
        self.update()
    
    def paintEvent(self, event):
        painter = QPainter(self)
        
        # 绘制背景
        painter.fillRect(self.rect(), QColor(45, 45, 45))
        
        if self.pixmap:
            # 计算缩放比例以适应显示区域
            scaled_pixmap = self.pixmap.scaled(
                self.size(), 
                Qt.KeepAspectRatio, 
                Qt.SmoothTransformation
            )
            
            # 计算图片在画布中的位置（居中）
            x = (self.width() - scaled_pixmap.width()) // 2
            y = (self.height() - scaled_pixmap.height()) // 2
            
            # 绘制图片
            painter.drawPixmap(x, y, scaled_pixmap)
            
            # 计算缩放比例
            scale_x = scaled_pixmap.width() / self.pixmap.width()
            scale_y = scaled_pixmap.height() / self.pixmap.height()
            
            # 转换裁剪框坐标到显示坐标
            display_rect = QRect(
                int(x + self.crop_rect.x() * scale_x),
                int(y + self.crop_rect.y() * scale_y),
                int(self.crop_rect.width() * scale_x),
                int(self.crop_rect.height() * scale_y)
            )
            
            # 绘制裁剪框
            pen = QPen(QColor(0, 255, 0), 2, Qt.SolidLine)
            painter.setPen(pen)
            painter.drawRect(display_rect)
            
            # 绘制半透明遮罩
            mask_color = QColor(0, 0, 0, 128)
            
            # 上遮罩
            painter.fillRect(x, y, scaled_pixmap.width(), display_rect.y() - y, mask_color)
            # 下遮罩
            painter.fillRect(x, display_rect.bottom(), scaled_pixmap.width(), 
                           y + scaled_pixmap.height() - display_rect.bottom(), mask_color)
            # 左遮罩
            painter.fillRect(x, display_rect.y(), display_rect.x() - x, 
                           display_rect.height(), mask_color)
            # 右遮罩
            painter.fillRect(display_rect.right(), display_rect.y(), 
                           x + scaled_pixmap.width() - display_rect.right(), 
                           display_rect.height(), mask_color)
            
            # 绘制角点标记
            handle_size = 6
            painter.setBrush(QColor(0, 255, 0))
            for corner in [
                display_rect.topLeft(),
                display_rect.topRight(),
                display_rect.bottomLeft(),
                display_rect.bottomRight()
            ]:
                painter.drawRect(
                    corner.x() - handle_size//2,
                    corner.y() - handle_size//2,
                    handle_size,
                    handle_size
                )
    
    def get_image_coords(self, pos):
        """将鼠标位置转换为图片坐标"""
        if not self.pixmap:
            return QPoint(0, 0)
        
        scaled_pixmap = self.pixmap.scaled(
            self.size(), 
            Qt.KeepAspectRatio, 
            Qt.SmoothTransformation
        )
        
        x = (self.width() - scaled_pixmap.width()) // 2
        y = (self.height() - scaled_pixmap.height()) // 2
        
        scale_x = self.pixmap.width() / scaled_pixmap.width()
        scale_y = self.pixmap.height() / scaled_pixmap.height()
        
        img_x = int((pos.x() - x) * scale_x)
        img_y = int((pos.y() - y) * scale_y)
        
        return QPoint(img_x, img_y)
    
    def mousePressEvent(self, event):
        if event.button() == Qt.RightButton and self.pixmap:
            img_pos = self.get_image_coords(event.pos())
            
            # 检查是否点击在裁剪框内
            if self.crop_rect.contains(img_pos):
                self.dragging = True
                self.drag_start_pos = img_pos
                self.drag_start_rect = QRect(self.crop_rect)
                self.setCursor(Qt.ClosedHandCursor)
    
    def mouseMoveEvent(self, event):
        if self.dragging and self.pixmap:
            img_pos = self.get_image_coords(event.pos())
            delta = img_pos - self.drag_start_pos
            
            new_rect = QRect(self.drag_start_rect)
            new_rect.translate(delta)
            
            # 限制在图片范围内
            new_rect.setX(max(0, min(new_rect.x(), self.pixmap.width() - new_rect.width())))
            new_rect.setY(max(0, min(new_rect.y(), self.pixmap.height() - new_rect.height())))
            
            self.crop_rect = new_rect
            self.crop_rect_changed.emit(self.crop_rect)
            self.update()
        elif self.pixmap:
            # 检查鼠标是否在裁剪框内，改变光标
            img_pos = self.get_image_coords(event.pos())
            if self.crop_rect.contains(img_pos):
                self.setCursor(Qt.OpenHandCursor)
            else:
                self.setCursor(Qt.ArrowCursor)
    
    def mouseReleaseEvent(self, event):
        if event.button() == Qt.RightButton:
            self.dragging = False
            self.setCursor(Qt.ArrowCursor)


class SpriteCropper(QMainWindow):
    """精灵图裁剪工具主窗口"""
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("精灵图裁剪工具")
        self.setMinimumSize(800, 600)
        
        self.current_image = None
        self.image_path = None
        
        self.setup_ui()
    
    def setup_ui(self):
        # 中央部件
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # 主布局
        main_layout = QHBoxLayout(central_widget)
        
        # 左侧：图片画布
        self.canvas = ImageCanvas()
        self.canvas.crop_rect_changed.connect(self.on_crop_rect_changed)
        main_layout.addWidget(self.canvas, stretch=1)
        
        # 右侧：控制面板
        control_panel = QWidget()
        control_panel.setMaximumWidth(250)
        control_layout = QVBoxLayout(control_panel)
        
        # 文件操作组
        file_group = QGroupBox("文件操作")
        file_layout = QVBoxLayout(file_group)
        
        self.load_btn = QPushButton("加载图片")
        self.load_btn.clicked.connect(self.load_image)
        file_layout.addWidget(self.load_btn)
        
        control_layout.addWidget(file_group)
        
        # 裁剪框设置组
        crop_group = QGroupBox("裁剪框设置 (像素)")
        crop_layout = QVBoxLayout(crop_group)
        
        # X坐标
        x_layout = QHBoxLayout()
        x_layout.addWidget(QLabel("X:"))
        self.x_spin = QSpinBox()
        self.x_spin.setRange(0, 9999)
        self.x_spin.valueChanged.connect(self.update_crop_from_spinbox)
        x_layout.addWidget(self.x_spin)
        crop_layout.addLayout(x_layout)
        
        # Y坐标
        y_layout = QHBoxLayout()
        y_layout.addWidget(QLabel("Y:"))
        self.y_spin = QSpinBox()
        self.y_spin.setRange(0, 9999)
        self.y_spin.valueChanged.connect(self.update_crop_from_spinbox)
        y_layout.addWidget(self.y_spin)
        crop_layout.addLayout(y_layout)
        
        # 宽度
        w_layout = QHBoxLayout()
        w_layout.addWidget(QLabel("宽:"))
        self.w_spin = QSpinBox()
        self.w_spin.setRange(1, 9999)
        self.w_spin.valueChanged.connect(self.update_crop_from_spinbox)
        w_layout.addWidget(self.w_spin)
        crop_layout.addLayout(w_layout)
        
        # 高度
        h_layout = QHBoxLayout()
        h_layout.addWidget(QLabel("高:"))
        self.h_spin = QSpinBox()
        self.h_spin.setRange(1, 9999)
        self.h_spin.valueChanged.connect(self.update_crop_from_spinbox)
        h_layout.addWidget(self.h_spin)
        crop_layout.addLayout(h_layout)
        
        control_layout.addWidget(crop_group)
        
        # 信息显示
        info_group = QGroupBox("信息")
        info_layout = QVBoxLayout(info_group)
        self.info_label = QLabel("请加载图片")
        self.info_label.setWordWrap(True)
        info_layout.addWidget(self.info_label)
        control_layout.addWidget(info_group)
        
        # 操作按钮
        self.save_btn = QPushButton("保存裁剪")
        self.save_btn.clicked.connect(self.save_crop)
        self.save_btn.setEnabled(False)
        control_layout.addWidget(self.save_btn)
        
        self.save_all_btn = QPushButton("批量裁剪 (精灵图)")
        self.save_all_btn.clicked.connect(self.save_all_frames)
        self.save_all_btn.setEnabled(False)
        control_layout.addWidget(self.save_all_btn)
        
        control_layout.addStretch()
        
        main_layout.addWidget(control_panel)
    
    def load_image(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, 
            "选择图片", 
            "", 
            "图片文件 (*.png *.jpg *.jpeg *.bmp *.gif *.webp)"
        )
        
        if file_path:
            self.image_path = file_path
            self.current_image = QImage(file_path)
            pixmap = QPixmap.fromImage(self.current_image)
            self.canvas.set_pixmap(pixmap)
            
            # 更新信息
            info = f"图片尺寸: {self.current_image.width()} x {self.current_image.height()}"
            self.info_label.setText(info)
            
            # 设置spinbox范围
            self.x_spin.setMaximum(self.current_image.width())
            self.y_spin.setMaximum(self.current_image.height())
            self.w_spin.setMaximum(self.current_image.width())
            self.h_spin.setMaximum(self.current_image.height())
            
            self.save_btn.setEnabled(True)
            self.save_all_btn.setEnabled(True)
    
    def on_crop_rect_changed(self, rect):
        """当裁剪框改变时更新spinbox"""
        self.x_spin.blockSignals(True)
        self.y_spin.blockSignals(True)
        self.w_spin.blockSignals(True)
        self.h_spin.blockSignals(True)
        
        self.x_spin.setValue(rect.x())
        self.y_spin.setValue(rect.y())
        self.w_spin.setValue(rect.width())
        self.h_spin.setValue(rect.height())
        
        self.x_spin.blockSignals(False)
        self.y_spin.blockSignals(False)
        self.w_spin.blockSignals(False)
        self.h_spin.blockSignals(False)
    
    def update_crop_from_spinbox(self):
        """从spinbox更新裁剪框"""
        if self.current_image:
            rect = QRect(
                self.x_spin.value(),
                self.y_spin.value(),
                self.w_spin.value(),
                self.h_spin.value()
            )
            
            # 限制在图片范围内
            rect.setX(min(rect.x(), self.current_image.width() - rect.width()))
            rect.setY(min(rect.y(), self.current_image.height() - rect.height()))
            
            self.canvas.set_crop_rect(rect)
    
    def save_crop(self):
        """保存当前裁剪区域"""
        if not self.current_image:
            return
        
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "保存裁剪图片",
            "",
            "PNG图片 (*.png);;JPEG图片 (*.jpg);;所有文件 (*.*)"
        )
        
        if file_path:
            rect = self.canvas.crop_rect
            cropped = self.current_image.copy(rect)
            
            if cropped.save(file_path):
                QMessageBox.information(self, "成功", f"已保存到: {file_path}")
            else:
                QMessageBox.critical(self, "错误", "保存失败！")
    
    def save_all_frames(self):
        """批量裁剪精灵图（按网格切割）"""
        if not self.current_image:
            return
        
        from PyQt5.QtWidgets import QDialog, QFormLayout, QDialogButtonBox
        
        # 弹出对话框询问行列数
        dialog = QDialog(self)
        dialog.setWindowTitle("批量裁剪设置")
        layout = QFormLayout(dialog)
        
        cols_spin = QSpinBox()
        cols_spin.setRange(1, 100)
        cols_spin.setValue(4)
        layout.addRow("列数:", cols_spin)
        
        rows_spin = QSpinBox()
        rows_spin.setRange(1, 100)
        rows_spin.setValue(1)
        layout.addRow("行数:", rows_spin)
        
        btn_box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btn_box.accepted.connect(dialog.accept)
        btn_box.rejected.connect(dialog.reject)
        layout.addRow(btn_box)
        
        if dialog.exec_() != QDialog.Accepted:
            return
        
        cols = cols_spin.value()
        rows = rows_spin.value()
        
        # 选择保存目录
        from PyQt5.QtWidgets import QFileDialog
        import os
        
        save_dir = QFileDialog.getExistingDirectory(self, "选择保存目录")
        if not save_dir:
            return
        
        rect = self.canvas.crop_rect
        frame_width = rect.width() // cols
        frame_height = rect.height() // rows
        
        saved_count = 0
        for row in range(rows):
            for col in range(cols):
                frame_rect = QRect(
                    rect.x() + col * frame_width,
                    rect.y() + row * frame_height,
                    frame_width,
                    frame_height
                )
                
                cropped = self.current_image.copy(frame_rect)
                file_name = f"frame_{row * cols + col:03d}.png"
                file_path = os.path.join(save_dir, file_name)
                
                if cropped.save(file_path):
                    saved_count += 1
        
        QMessageBox.information(
            self, 
            "完成", 
            f"成功保存 {saved_count} 帧到:\n{save_dir}"
        )


def main():
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    
    # 设置深色主题
    app.setStyleSheet("""
        QMainWindow {
            background-color: #1e1e1e;
        }
        QWidget {
            background-color: #1e1e1e;
            color: #d4d4d4;
        }
        QGroupBox {
            border: 1px solid #555;
            border-radius: 5px;
            margin-top: 10px;
            padding-top: 10px;
        }
        QGroupBox::title {
            subcontrol-origin: margin;
            left: 10px;
            padding: 0 5px;
        }
        QPushButton {
            background-color: #0e639c;
            border: none;
            padding: 8px 16px;
            border-radius: 3px;
            color: white;
        }
        QPushButton:hover {
            background-color: #1177bb;
        }
        QPushButton:disabled {
            background-color: #555;
            color: #888;
        }
        QSpinBox {
            background-color: #3c3c3c;
            border: 1px solid #555;
            padding: 4px;
            border-radius: 3px;
        }
        QLabel {
            color: #d4d4d4;
        }
    """)
    
    window = SpriteCropper()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
