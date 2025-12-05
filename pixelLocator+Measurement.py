import sys
import os
import json
from datetime import datetime
from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from PyQt5.QtGui import *
from PIL import Image

class CustomGraphicsView(QGraphicsView):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent_window = parent
        self.setRenderHint(QPainter.Antialiasing)
        self.setRenderHint(QPainter.SmoothPixmapTransform)
        self.setMouseTracking(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorUnderMouse)
        self.setViewportUpdateMode(QGraphicsView.FullViewportUpdate)
        self.setOptimizationFlag(QGraphicsView.DontAdjustForAntialiasing, True)
        self.setCacheMode(QGraphicsView.CacheBackground)
        
        # Panning state
        self.is_panning = False
        self.pan_start = QPoint()
        
    def wheelEvent(self, event):
        """Handle mouse wheel events for zooming - FIXED VERSION"""
        if event.modifiers() & Qt.ControlModifier:
            # Get current mouse position in scene coordinates
            old_pos = self.mapToScene(event.pos())
            
            # Calculate zoom factor
            zoom_factor = 1.15 if event.angleDelta().y() > 0 else 1/1.15
            
            # Apply zoom
            self.scale(zoom_factor, zoom_factor)
            
            # Update zoom label in parent
            if self.parent_window:
                self.parent_window.update_zoom_label()
            
            event.accept()
        else:
            # Regular scrolling - let the parent handle it
            super().wheelEvent(event)
    
    def mousePressEvent(self, event):
        """Handle mouse press events"""
        # Let parent handle the event first
        if self.parent_window:
            if not self.parent_window.handle_mouse_press(event):
                super().mousePressEvent(event)
        else:
            super().mousePressEvent(event)
    
    def mouseReleaseEvent(self, event):
        """Handle mouse release events"""
        # Let parent handle the event first
        if self.parent_window:
            if not self.parent_window.handle_mouse_release(event):
                super().mouseReleaseEvent(event)
        else:
            super().mouseReleaseEvent(event)
    
    def mouseMoveEvent(self, event):
        """Handle mouse move events"""
        # Let parent handle the event first
        if self.parent_window:
            if not self.parent_window.handle_mouse_move(event):
                super().mouseMoveEvent(event)
        else:
            super().mouseMoveEvent(event)

class FastImageMeasurementTool(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Fast Image Measurement Tool")
        self.setGeometry(100, 100, 1400, 900)
        
        # Central widget
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        
        # Main layout
        self.main_layout = QHBoxLayout(self.central_widget)
        
        # Left panel for controls
        self.left_panel = QFrame()
        self.left_panel.setFixedWidth(300)
        self.left_panel.setFrameShape(QFrame.StyledPanel)
        self.main_layout.addWidget(self.left_panel)
        
        # Graphics view for image display - using our custom class
        self.graphics_view = CustomGraphicsView(self)
        self.main_layout.addWidget(self.graphics_view)
        
        # Graphics scene
        self.scene = QGraphicsScene()
        self.graphics_view.setScene(self.scene)
        
        # Image and measurements
        self.image_item = None
        self.original_image = None
        self.current_pixmap = None
        self.scale_factor = 1.0
        
        # Measurements
        self.measurements = []
        self.selected_measurement = None
        self.selected_point = None
        self.current_mode = "select"  # select, point, distance, rectangle, circle
        
        # Drawing state
        self.is_drawing = False
        self.start_point = None
        self.current_point = None
        self.temp_items = []
        
        # Settings - Changed to minimum values
        self.line_width = 1  # Minimum line width
        self.point_radius = 1  # Minimum point radius
        self.handle_size = 3  # Reduced handle size for pixel precision
        
        # Colors - Changed text and lines to blue
        self.colors = {
            "line": QColor(0, 120, 215),      # Blue
            "rectangle": QColor(0, 120, 215),  # Blue
            "circle": QColor(0, 120, 215),     # Blue
            "point": QColor(0, 120, 215),      # Blue
            "selected": QColor(255, 140, 0),   # Orange for selected
            "handle": QColor(255, 255, 0),     # Yellow handles
            "text": QColor(0, 120, 215)        # Blue text
        }
        
        self.setup_ui()
        self.setup_shortcuts()
    
    def setup_ui(self):
        # Left panel layout
        left_layout = QVBoxLayout(self.left_panel)
        
        # File operations
        file_group = QGroupBox("File Operations")
        file_layout = QVBoxLayout()
        
        self.btn_open = QPushButton("Open Image")
        self.btn_open.clicked.connect(self.open_image)
        file_layout.addWidget(self.btn_open)
        
        self.btn_save = QPushButton("Save Measurements")
        self.btn_save.clicked.connect(self.save_measurements)
        file_layout.addWidget(self.btn_save)
        
        self.btn_load = QPushButton("Load Measurements")
        self.btn_load.clicked.connect(self.load_measurements)
        file_layout.addWidget(self.btn_load)
        
        self.btn_export = QPushButton("Export Image")
        self.btn_export.clicked.connect(self.export_image)
        file_layout.addWidget(self.btn_export)
        
        file_group.setLayout(file_layout)
        left_layout.addWidget(file_group)
        
        # Tool selection
        tool_group = QGroupBox("Measurement Tools")
        tool_layout = QVBoxLayout()
        
        self.tool_button_group = QButtonGroup()
        
        self.btn_select = QRadioButton("Select/Edit")
        self.btn_select.setChecked(True)
        self.btn_select.toggled.connect(lambda: self.set_mode("select"))
        self.tool_button_group.addButton(self.btn_select)
        tool_layout.addWidget(self.btn_select)
        
        self.btn_point = QRadioButton("Point")
        self.btn_point.toggled.connect(lambda: self.set_mode("point"))
        self.tool_button_group.addButton(self.btn_point)
        tool_layout.addWidget(self.btn_point)
        
        self.btn_distance = QRadioButton("Distance")
        self.btn_distance.toggled.connect(lambda: self.set_mode("distance"))
        self.tool_button_group.addButton(self.btn_distance)
        tool_layout.addWidget(self.btn_distance)
        
        self.btn_rectangle = QRadioButton("Rectangle")
        self.btn_rectangle.toggled.connect(lambda: self.set_mode("rectangle"))
        self.tool_button_group.addButton(self.btn_rectangle)
        tool_layout.addWidget(self.btn_rectangle)
        
        self.btn_circle = QRadioButton("Circle")
        self.btn_circle.toggled.connect(lambda: self.set_mode("circle"))
        self.tool_button_group.addButton(self.btn_circle)
        tool_layout.addWidget(self.btn_circle)
        
        tool_group.setLayout(tool_layout)
        left_layout.addWidget(tool_group)
        
        # Size controls for pixel-precise drawing
        size_group = QGroupBox("Drawing Size Controls")
        size_layout = QVBoxLayout()
        
        # Line width control
        line_width_layout = QHBoxLayout()
        line_width_layout.addWidget(QLabel("Line Width:"))
        self.spin_line_width = QSpinBox()
        self.spin_line_width.setRange(1, 20)  # Minimum 1 pixel
        self.spin_line_width.setValue(self.line_width)
        self.spin_line_width.valueChanged.connect(self.update_line_width)
        line_width_layout.addWidget(self.spin_line_width)
        size_layout.addLayout(line_width_layout)
        
        # Point radius control
        point_radius_layout = QHBoxLayout()
        point_radius_layout.addWidget(QLabel("Point Radius:"))
        self.spin_point_radius = QSpinBox()
        self.spin_point_radius.setRange(1, 20)  # Minimum 1 pixel
        self.spin_point_radius.setValue(self.point_radius)
        self.spin_point_radius.valueChanged.connect(self.update_point_radius)
        point_radius_layout.addWidget(self.spin_point_radius)
        size_layout.addLayout(point_radius_layout)
        
        # Pixel snapping option
        self.chk_pixel_snap = QCheckBox("Pixel Snapping")
        self.chk_pixel_snap.setChecked(True)  # Enabled by default
        size_layout.addWidget(self.chk_pixel_snap)
        
        size_group.setLayout(size_layout)
        left_layout.addWidget(size_group)
        
        # Zoom controls
        zoom_group = QGroupBox("Zoom Controls")
        zoom_layout = QHBoxLayout()
        
        self.btn_zoom_in = QPushButton("+")
        self.btn_zoom_in.clicked.connect(self.zoom_in)
        zoom_layout.addWidget(self.btn_zoom_in)
        
        self.btn_zoom_out = QPushButton("-")
        self.btn_zoom_out.clicked.connect(self.zoom_out)
        zoom_layout.addWidget(self.btn_zoom_out)
        
        self.btn_zoom_reset = QPushButton("Reset")
        self.btn_zoom_reset.clicked.connect(self.reset_zoom)
        zoom_layout.addWidget(self.btn_zoom_reset)
        
        self.lbl_zoom = QLabel("100%")
        zoom_layout.addWidget(self.lbl_zoom)
        
        zoom_group.setLayout(zoom_layout)
        left_layout.addWidget(zoom_group)
        
        # Measurements list
        list_group = QGroupBox("Measurements")
        list_layout = QVBoxLayout()
        
        self.list_measurements = QListWidget()
        self.list_measurements.itemClicked.connect(self.select_from_list)
        list_layout.addWidget(self.list_measurements)
        
        self.btn_clear = QPushButton("Clear All")
        self.btn_clear.clicked.connect(self.clear_measurements)
        list_layout.addWidget(self.btn_clear)
        
        list_group.setLayout(list_layout)
        left_layout.addWidget(list_group)
        
        # Info panel
        info_group = QGroupBox("Info")
        info_layout = QVBoxLayout()
        
        self.lbl_info = QLabel("No image loaded")
        self.lbl_info.setWordWrap(True)
        info_layout.addWidget(self.lbl_info)
        
        info_group.setLayout(info_layout)
        left_layout.addWidget(info_group)
        
        left_layout.addStretch()
        
        # Status bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
    
    def setup_shortcuts(self):
        QShortcut(QKeySequence("Ctrl+O"), self).activated.connect(self.open_image)
        QShortcut(QKeySequence("Ctrl+S"), self).activated.connect(self.save_measurements)
        QShortcut(QKeySequence("Delete"), self).activated.connect(self.delete_selected)
        QShortcut(QKeySequence("Escape"), self).activated.connect(self.deselect_all)
        QShortcut(QKeySequence("Ctrl++"), self).activated.connect(self.zoom_in)
        QShortcut(QKeySequence("Ctrl+-"), self).activated.connect(self.zoom_out)
        QShortcut(QKeySequence("Ctrl+0"), self).activated.connect(self.reset_zoom)
    
    def update_line_width(self, value):
        """Update line width for all drawings"""
        self.line_width = value
        self.redraw_measurements()
    
    def update_point_radius(self, value):
        """Update point radius"""
        self.point_radius = value
        self.redraw_measurements()
    
    def snap_to_pixel(self, x, y):
        """Snap coordinates to nearest pixel integer"""
        if self.chk_pixel_snap.isChecked():
            return round(x), round(y)
        return x, y
    
    def snap_point_to_pixel(self, point):
        """Snap QPointF to nearest pixel integer"""
        if self.chk_pixel_snap.isChecked():
            return QPointF(round(point.x()), round(point.y()))
        return point
    
    def set_mode(self, mode):
        self.current_mode = mode
        self.deselect_all()
        self.clear_temp_items()
        
        # Update cursor
        if mode == "select":
            self.graphics_view.setCursor(Qt.ArrowCursor)
        else:
            self.graphics_view.setCursor(Qt.CrossCursor)
        
        # Update drag mode
        if mode == "select":
            self.graphics_view.setDragMode(QGraphicsView.NoDrag)
        else:
            self.graphics_view.setDragMode(QGraphicsView.NoDrag)
    
    def handle_mouse_press(self, event):
        """Handle mouse press events - called by custom graphics view"""
        if event.button() == Qt.LeftButton and self.image_item:
            # Get scene position and snap to pixel if enabled
            scene_pos = self.graphics_view.mapToScene(event.pos())
            snapped_pos = self.snap_point_to_pixel(scene_pos)
            
            if self.current_mode == "select":
                # Check if clicked on a handle or measurement
                clicked_item = self.get_clicked_measurement(scene_pos)
                if clicked_item:
                    self.selected_measurement = clicked_item
                    self.selected_point = self.get_clicked_point(scene_pos, clicked_item)
                    self.redraw_measurements()
                    return True
                else:
                    self.deselect_all()
                    
            elif self.current_mode == "point":
                # Add point immediately with pixel snapping
                x, y = self.snap_to_pixel(snapped_pos.x(), snapped_pos.y())
                self.add_point(x, y)
                return True
                
            elif self.current_mode in ["distance", "rectangle", "circle"]:
                # Start drawing with pixel snapping
                self.start_drawing(snapped_pos)
                return True
        
        elif event.button() == Qt.MiddleButton or (event.button() == Qt.LeftButton and event.modifiers() & Qt.AltModifier):
            # Enable panning with middle button or Alt+Left
            self.graphics_view.is_panning = True
            self.graphics_view.pan_start = event.pos()
            self.graphics_view.setCursor(Qt.ClosedHandCursor)
            return True
        
        return False
    
    def handle_mouse_release(self, event):
        """Handle mouse release events - called by custom graphics view"""
        if event.button() == Qt.LeftButton and self.is_drawing:
            # Finish drawing with pixel snapping
            scene_pos = self.graphics_view.mapToScene(event.pos())
            snapped_pos = self.snap_point_to_pixel(scene_pos)
            self.finish_drawing(snapped_pos)
            return True
        
        elif event.button() == Qt.MiddleButton or (event.button() == Qt.LeftButton and event.modifiers() & Qt.AltModifier):
            # Disable panning
            self.graphics_view.is_panning = False
            self.graphics_view.setCursor(Qt.ArrowCursor if self.current_mode == "select" else Qt.CrossCursor)
            return True
        
        elif event.button() == Qt.LeftButton and self.selected_measurement and self.selected_point:
            # Finish dragging selected point
            self.redraw_measurements()
            return True
        
        return False
    
    def handle_mouse_move(self, event):
        """Handle mouse move events - called by custom graphics view"""
        # Get scene position
        scene_pos = self.graphics_view.mapToScene(event.pos())
        
        # Handle panning
        if self.graphics_view.is_panning:
            delta = event.pos() - self.graphics_view.pan_start
            self.graphics_view.pan_start = event.pos()
            
            # Pan the view
            h_bar = self.graphics_view.horizontalScrollBar()
            v_bar = self.graphics_view.verticalScrollBar()
            h_bar.setValue(h_bar.value() - delta.x())
            v_bar.setValue(v_bar.value() - delta.y())
            return True
        
        # Update status with coordinates (show snapped coordinates)
        if self.image_item and self.current_pixmap:
            if 0 <= scene_pos.x() < self.current_pixmap.width() and \
               0 <= scene_pos.y() < self.current_pixmap.height():
                
                # Show snapped coordinates if pixel snapping is enabled
                if self.chk_pixel_snap.isChecked():
                    snapped_x, snapped_y = self.snap_to_pixel(scene_pos.x(), scene_pos.y())
                    coord_text = f"Snapped: ({int(snapped_x)}, {int(snapped_y)})"
                else:
                    coord_text = f"Position: ({int(scene_pos.x())}, {int(scene_pos.y())})"
                
                # Get pixel color
                if self.original_image:
                    x, y = int(scene_pos.x()), int(scene_pos.y())
                    if 0 <= x < self.original_image.width() and 0 <= y < self.original_image.height():
                        pixel = self.original_image.pixelColor(x, y)
                        color_info = f"RGB: ({pixel.red()}, {pixel.green()}, {pixel.blue()})"
                    else:
                        color_info = ""
                else:
                    color_info = ""
                
                # Update scale factor for status bar
                transform = self.graphics_view.transform()
                scale_x = transform.m11()
                self.status_bar.showMessage(f"{coord_text} | {color_info} | Zoom: {int(scale_x * 100)}%")
        
        # Handle dragging selected point WITHOUT moving the view
        if (self.current_mode == "select" and 
            self.selected_measurement and 
            self.selected_point and 
            event.buttons() & Qt.LeftButton):
            
            # Snap to pixel when moving
            snapped_pos = self.snap_point_to_pixel(scene_pos)
            
            # Store current view transform BEFORE moving point
            transform = self.graphics_view.transform()
            h_scroll = self.graphics_view.horizontalScrollBar().value()
            v_scroll = self.graphics_view.verticalScrollBar().value()
            
            # Move the point
            self.move_selected_point(snapped_pos)
            
            # Restore view transform and scroll positions to prevent drift
            self.graphics_view.setTransform(transform)
            self.graphics_view.horizontalScrollBar().setValue(h_scroll)
            self.graphics_view.verticalScrollBar().setValue(v_scroll)
            
            return True
            
        # Handle drawing updates
        elif self.is_drawing and self.current_mode in ["distance", "rectangle", "circle"]:
            # Snap to pixel during drawing
            snapped_pos = self.snap_point_to_pixel(scene_pos)
            self.update_drawing(snapped_pos)
            return True
        
        return False
    
    def start_drawing(self, pos):
        """Start drawing a new measurement"""
        self.is_drawing = True
        # Store snapped coordinates
        snapped_x, snapped_y = self.snap_to_pixel(pos.x(), pos.y())
        self.start_point = (snapped_x, snapped_y)
        self.current_point = (snapped_x, snapped_y)
        
        # Create temporary item based on mode
        if self.current_mode == "distance":
            self.create_temp_line()
        elif self.current_mode == "rectangle":
            self.create_temp_rectangle()
        elif self.current_mode == "circle":
            self.create_temp_circle()
    
    def update_drawing(self, pos):
        """Update temporary drawing"""
        # Update with snapped coordinates
        snapped_x, snapped_y = self.snap_to_pixel(pos.x(), pos.y())
        self.current_point = (snapped_x, snapped_y)
        
        # Clear temporary items
        self.clear_temp_items()
        
        # Redraw temporary item
        if self.current_mode == "distance":
            self.create_temp_line()
        elif self.current_mode == "rectangle":
            self.create_temp_rectangle()
        elif self.current_mode == "circle":
            self.create_temp_circle()
    
    def finish_drawing(self, pos):
        """Finish drawing and create measurement"""
        self.is_drawing = False
        
        # Use snapped coordinates for final measurement
        snapped_x, snapped_y = self.snap_to_pixel(pos.x(), pos.y())
        
        if self.current_mode == "distance":
            x1, y1 = self.start_point
            x2, y2 = snapped_x, snapped_y
            distance = ((x2 - x1)**2 + (y2 - y1)**2)**0.5
            self.add_measurement({
                "type": "distance",
                "points": [(x1, y1), (x2, y2)],
                "distance": distance,
                "color": "line"
            })
            
        elif self.current_mode == "rectangle":
            x1, y1 = self.start_point
            x2, y2 = snapped_x, snapped_y
            
            # For rectangle, always use min/max for width/height
            x_min, x_max = min(x1, x2), max(x1, x2)
            y_min, y_max = min(y1, y2), max(y1, y2)
            width = x_max - x_min
            height = y_max - y_min
            area = width * height
            
            # Store all 4 points for better editing
            self.add_measurement({
                "type": "rectangle",
                "points": [(x_min, y_min), (x_max, y_max)],
                "width": width,
                "height": height,
                "area": area,
                "color": "rectangle"
            })
            
        elif self.current_mode == "circle":
            x1, y1 = self.start_point
            x2, y2 = snapped_x, snapped_y
            radius = ((x2 - x1)**2 + (y2 - y1)**2)**0.5
            area = 3.14159 * radius**2
            
            self.add_measurement({
                "type": "circle",
                "center": (x1, y1),
                "radius": radius,
                "area": area,
                "color": "circle"
            })
        
        # Clear temporary items
        self.clear_temp_items()
        self.start_point = None
        self.current_point = None
    
    def create_temp_line(self):
        """Create temporary line for distance measurement"""
        if self.start_point and self.current_point:
            pen = QPen(self.colors["line"])
            pen.setWidth(self.line_width)
            line = self.scene.addLine(
                self.start_point[0], self.start_point[1],
                self.current_point[0], self.current_point[1],
                pen
            )
            self.temp_items.append(line)
    
    def create_temp_rectangle(self):
        """Create temporary rectangle"""
        if self.start_point and self.current_point:
            pen = QPen(self.colors["rectangle"])
            pen.setWidth(self.line_width)
            x1, y1 = self.start_point
            x2, y2 = self.current_point
            x_min, x_max = min(x1, x2), max(x1, x2)
            y_min, y_max = min(y1, y2), max(y1, y2)
            
            rect = QRectF(x_min, y_min, x_max - x_min, y_max - y_min)
            rectangle = self.scene.addRect(rect, pen)
            self.temp_items.append(rectangle)
    
    def create_temp_circle(self):
        """Create temporary circle"""
        if self.start_point and self.current_point:
            radius = ((self.current_point[0] - self.start_point[0])**2 + 
                     (self.current_point[1] - self.start_point[1])**2)**0.5
            pen = QPen(self.colors["circle"])
            pen.setWidth(self.line_width)
            circle = self.scene.addEllipse(
                self.start_point[0] - radius, self.start_point[1] - radius,
                radius * 2, radius * 2, pen
            )
            self.temp_items.append(circle)
    
    def clear_temp_items(self):
        """Clear temporary drawing items"""
        for item in self.temp_items:
            self.scene.removeItem(item)
        self.temp_items.clear()
    
    def open_image(self):
        """Open an image file"""
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Open Image", "",
            "Images (*.png *.jpg *.jpeg *.bmp *.tiff *.tif *.gif)"
        )
        
        if file_path:
            try:
                # Try loading directly with QImage first (simpler and often more reliable)
                qimage = QImage(file_path)
                
                if qimage.isNull():
                    # Fallback to PIL if QImage fails
                    pil_image = Image.open(file_path)
                    if pil_image.mode != 'RGB':
                        pil_image = pil_image.convert('RGB')
                    
                    # Convert to numpy array then to QImage
                    import numpy as np
                    data = pil_image.tobytes("raw", "RGB")
                    qimage = QImage(data, pil_image.width, pil_image.height, 
                                pil_image.width * 3, QImage.Format_RGB888)
                
                self.original_image = qimage
                
                # Clear scene
                self.scene.clear()
                self.image_item = None
                
                # Add image to scene
                pixmap = QPixmap.fromImage(qimage)
                self.current_pixmap = pixmap
                self.image_item = self.scene.addPixmap(pixmap)
                self.scene.setSceneRect(0, 0, pixmap.width(), pixmap.height())
                
                # Reset view
                self.reset_zoom()
                
                # Clear measurements
                self.clear_measurements()
                
                # Update info
                self.lbl_info.setText(
                    f"Image: {os.path.basename(file_path)}\n"
                    f"Size: {pixmap.width()} x {pixmap.height()} pixels\n"
                    f"Pixel Snapping: {'Enabled' if self.chk_pixel_snap.isChecked() else 'Disabled'}"
                )
                
                self.status_bar.showMessage(f"Loaded: {os.path.basename(file_path)}")
                
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to load image: {str(e)}\n\nError type: {type(e).__name__}")
    
    def zoom_in(self):
        """Zoom in"""
        self.graphics_view.scale(1.2, 1.2)
        self.update_zoom_label()
    
    def zoom_out(self):
        """Zoom out"""
        self.graphics_view.scale(0.833, 0.833)
        self.update_zoom_label()
    
    def reset_zoom(self):
        """Reset zoom to fit image"""
        if self.image_item:
            self.graphics_view.resetTransform()
            self.graphics_view.fitInView(self.image_item, Qt.KeepAspectRatio)
            self.update_zoom_label()
    
    def update_zoom_label(self):
        """Update zoom percentage display"""
        # Get the current transform matrix
        transform = self.graphics_view.transform()
        scale_x = transform.m11()
        self.scale_factor = scale_x
        zoom_percent = int(scale_x * 100)
        self.lbl_zoom.setText(f"{zoom_percent}%")
    
    def add_point(self, x, y):
        """Add a point measurement with integer coordinates"""
        # Ensure integer coordinates for pixel precision
        x, y = int(round(x)), int(round(y))
        measurement = {
            "type": "point",
            "x": x,
            "y": y,
            "color": "point"
        }
        self.add_measurement(measurement)
    
    def add_measurement(self, measurement):
        """Add a measurement to the list and redraw"""
        measurement["id"] = len(self.measurements) + 1
        measurement["timestamp"] = datetime.now().isoformat()
        
        # Ensure pixel precision for all coordinates
        if measurement["type"] == "point":
            measurement["x"] = int(round(measurement["x"]))
            measurement["y"] = int(round(measurement["y"]))
        elif measurement["type"] == "distance":
            points = measurement["points"]
            measurement["points"] = [(int(round(x)), int(round(y))) for x, y in points]
        elif measurement["type"] == "rectangle":
            points = measurement["points"]
            measurement["points"] = [(int(round(x)), int(round(y))) for x, y in points]
            measurement["width"] = int(round(measurement["width"]))
            measurement["height"] = int(round(measurement["height"]))
            measurement["area"] = int(round(measurement["area"]))
        elif measurement["type"] == "circle":
            center = measurement["center"]
            measurement["center"] = (int(round(center[0])), int(round(center[1])))
            measurement["radius"] = int(round(measurement["radius"]))
            measurement["area"] = int(round(measurement["area"]))
        
        self.measurements.append(measurement)
        self.update_measurement_list()
        self.redraw_measurements()
        self.status_bar.showMessage(f"Added measurement: {measurement['type']}")
    
    def get_clicked_measurement(self, pos):
        """Find which measurement was clicked"""
        tolerance = 10 / max(self.scale_factor, 0.1)  # Adjust tolerance based on zoom
        
        for measurement in reversed(self.measurements):
            if self.is_point_near_measurement(pos.x(), pos.y(), measurement, tolerance):
                return measurement
        
        return None
    
    def get_clicked_point(self, pos, measurement):
        """Find which point of a measurement was clicked - now with more intuitive handles"""
        tolerance = 8 / max(self.scale_factor, 0.1)  # Smaller tolerance for more precise selection
        
        if measurement["type"] == "point":
            if abs(pos.x() - measurement["x"]) <= tolerance and abs(pos.y() - measurement["y"]) <= tolerance:
                return "center"
                
        elif measurement["type"] == "distance":
            points = measurement["points"]
            for i, (px, py) in enumerate(points):
                if abs(pos.x() - px) <= tolerance and abs(pos.y() - py) <= tolerance:
                    return i
                    
        elif measurement["type"] == "rectangle":
            points = measurement["points"]
            x_min, y_min = points[0]
            x_max, y_max = points[1]
            
            # Check corners first
            corners = [
                (x_min, y_min, "top-left"),
                (x_max, y_min, "top-right"),
                (x_max, y_max, "bottom-right"),
                (x_min, y_max, "bottom-left")
            ]
            
            for px, py, name in corners:
                if abs(pos.x() - px) <= tolerance and abs(pos.y() - py) <= tolerance:
                    return name
            
            # Check edges (midpoints)
            mid_x = (x_min + x_max) / 2
            mid_y = (y_min + y_max) / 2
            
            if abs(pos.x() - mid_x) <= tolerance and abs(pos.y() - y_min) <= tolerance:
                return "top"
            if abs(pos.x() - x_max) <= tolerance and abs(pos.y() - mid_y) <= tolerance:
                return "right"
            if abs(pos.x() - mid_x) <= tolerance and abs(pos.y() - y_max) <= tolerance:
                return "bottom"
            if abs(pos.x() - x_min) <= tolerance and abs(pos.y() - mid_y) <= tolerance:
                return "left"
                    
        elif measurement["type"] == "circle":
            center = measurement["center"]
            radius = measurement["radius"]
            
            # Check center
            if abs(pos.x() - center[0]) <= tolerance and abs(pos.y() - center[1]) <= tolerance:
                return "center"
            
            # Check 4 points on circumference for easier resizing
            points = [
                (center[0] + radius, center[1], "right"),
                (center[0] - radius, center[1], "left"),
                (center[0], center[1] + radius, "bottom"),
                (center[0], center[1] - radius, "top")
            ]
            
            for px, py, name in points:
                if abs(pos.x() - px) <= tolerance and abs(pos.y() - py) <= tolerance:
                    return name
        
        return None
    
    def is_point_near_measurement(self, x, y, measurement, tolerance):
        """Check if a point is near a measurement"""
        if measurement["type"] == "point":
            return abs(x - measurement["x"]) <= tolerance and abs(y - measurement["y"]) <= tolerance
            
        elif measurement["type"] == "distance":
            x1, y1 = measurement["points"][0]
            x2, y2 = measurement["points"][1]
            
            line_length = measurement["distance"]
            if line_length == 0:
                return False
            
            # Project point onto line
            dx, dy = x2 - x1, y2 - y1
            t = ((x - x1) * dx + (y - y1) * dy) / (dx*dx + dy*dy)
            t = max(0, min(1, t))
            
            proj_x = x1 + t * dx
            proj_y = y1 + t * dy
            
            distance = ((x - proj_x)**2 + (y - proj_y)**2)**0.5
            return distance <= tolerance
            
        elif measurement["type"] == "rectangle":
            points = measurement["points"]
            x1, y1 = points[0]
            x2, y2 = points[1]
            x_min, x_max = min(x1, x2), max(x1, x2)
            y_min, y_max = min(y1, y2), max(y1, y2)
            
            return (x_min - tolerance <= x <= x_max + tolerance and 
                    y_min - tolerance <= y <= y_max + tolerance)
                    
        elif measurement["type"] == "circle":
            cx, cy = measurement["center"]
            radius = measurement["radius"]
            distance = ((x - cx)**2 + (y - cy)**2)**0.5
            return abs(distance - radius) <= tolerance
            
        return False
    
    def move_selected_point(self, pos):
        """Move the selected point to a new position with pixel snapping"""
        if not self.selected_measurement or not self.selected_point:
            return
        
        measurement = self.selected_measurement
        # Snap new position to pixel
        new_x, new_y = self.snap_to_pixel(pos.x(), pos.y())
        new_x, new_y = int(round(new_x)), int(round(new_y))
        
        if measurement["type"] == "point":
            measurement["x"] = new_x
            measurement["y"] = new_y
            
        elif measurement["type"] == "distance":
            if isinstance(self.selected_point, int):
                points = measurement["points"]
                points[self.selected_point] = (new_x, new_y)
                x1, y1 = points[0]
                x2, y2 = points[1]
                measurement["distance"] = ((x2 - x1)**2 + (y2 - y1)**2)**0.5
                
        elif measurement["type"] == "rectangle":
            points = measurement["points"]
            x_min, y_min = points[0]
            x_max, y_max = points[1]
            
            if self.selected_point == "top-left":
                x_min, y_min = new_x, new_y
            elif self.selected_point == "top-right":
                x_max, y_min = new_x, new_y
            elif self.selected_point == "bottom-right":
                x_max, y_max = new_x, new_y
            elif self.selected_point == "bottom-left":
                x_min, y_max = new_x, new_y
            elif self.selected_point == "top":
                y_min = new_y
            elif self.selected_point == "right":
                x_max = new_x
            elif self.selected_point == "bottom":
                y_max = new_y
            elif self.selected_point == "left":
                x_min = new_x
            
            # Ensure proper ordering
            new_x_min, new_x_max = min(x_min, x_max), max(x_min, x_max)
            new_y_min, new_y_max = min(y_min, y_max), max(y_min, y_max)
            
            measurement["points"] = [(new_x_min, new_y_min), (new_x_max, new_y_max)]
            measurement["width"] = new_x_max - new_x_min
            measurement["height"] = new_y_max - new_y_min
            measurement["area"] = measurement["width"] * measurement["height"]
                
        elif measurement["type"] == "circle":
            center = measurement["center"]
            radius = measurement["radius"]
            
            if self.selected_point == "center":
                measurement["center"] = (new_x, new_y)
            elif self.selected_point == "right":
                measurement["radius"] = max(1, new_x - center[0])
            elif self.selected_point == "left":
                measurement["radius"] = max(1, center[0] - new_x)
            elif self.selected_point == "bottom":
                measurement["radius"] = max(1, new_y - center[1])
            elif self.selected_point == "top":
                measurement["radius"] = max(1, center[1] - new_y)
            
            measurement["area"] = int(round(3.14159 * measurement["radius"]**2))
        
        self.update_measurement_list()
        self.redraw_measurements()
    
    def redraw_measurements(self):
        """Redraw all measurements on the scene with pixel precision WITHOUT resetting view"""
        # Save the current view state
        transform = self.graphics_view.transform()
        h_scroll = self.graphics_view.horizontalScrollBar().value()
        v_scroll = self.graphics_view.verticalScrollBar().value()
        
        # Clear existing measurement items (but keep image and temp items)
        items_to_remove = []
        for item in self.scene.items():
            if item != self.image_item and item not in self.temp_items:
                items_to_remove.append(item)
        
        for item in items_to_remove:
            self.scene.removeItem(item)
        
        # Draw all measurements with current settings
        for measurement in self.measurements:
            # Use blue for all measurements
            color = self.colors["line"]
            if measurement == self.selected_measurement:
                color = self.colors["selected"]
            
            pen = QPen(color)
            pen.setWidth(self.line_width)
            
            if measurement["type"] == "point":
                # Draw point with integer coordinates
                brush = QBrush(color)
                ellipse = self.scene.addEllipse(
                    measurement["x"] - self.point_radius,
                    measurement["y"] - self.point_radius,
                    self.point_radius * 2,
                    self.point_radius * 2,
                    pen, brush
                )
                
                # Draw text in blue
                text = self.scene.addText(f"({measurement['x']}, {measurement['y']})")
                text.setDefaultTextColor(self.colors["text"])
                text.setPos(measurement["x"] + 10, measurement["y"] - 10)
                
            elif measurement["type"] == "distance":
                points = measurement["points"]
                x1, y1 = points[0]
                x2, y2 = points[1]
                
                # Draw line with integer coordinates
                line = self.scene.addLine(x1, y1, x2, y2, pen)
                
                # Draw endpoints
                brush = QBrush(color)
                self.scene.addEllipse(
                    x1 - self.point_radius, y1 - self.point_radius,
                    self.point_radius * 2, self.point_radius * 2,
                    pen, brush
                )
                self.scene.addEllipse(
                    x2 - self.point_radius, y2 - self.point_radius,
                    self.point_radius * 2, self.point_radius * 2,
                    pen, brush
                )
                
                # Draw distance text in blue
                mid_x = (x1 + x2) / 2
                mid_y = (y1 + y2) / 2
                text = self.scene.addText(f"{measurement['distance']:.1f} px")
                text.setDefaultTextColor(self.colors["text"])
                text.setPos(mid_x, mid_y)
                
            elif measurement["type"] == "rectangle":
                points = measurement["points"]
                x1, y1 = points[0]
                x2, y2 = points[1]
                
                # Draw rectangle with integer coordinates
                rect = self.scene.addRect(
                    x1, y1, x2 - x1, y2 - y1, pen
                )
                
                # Draw dimension text in blue
                mid_x = (x1 + x2) / 2
                
                text1 = self.scene.addText(f"W: {measurement['width']} px")
                text1.setDefaultTextColor(self.colors["text"])
                text1.setPos(mid_x - 20, y1 - 40)
                
                text2 = self.scene.addText(f"H: {measurement['height']} px")
                text2.setDefaultTextColor(self.colors["text"])
                text2.setPos(mid_x - 20, y1 - 25)
                
                text3 = self.scene.addText(f"A: {measurement['area']} px²")
                text3.setDefaultTextColor(self.colors["text"])
                text3.setPos(mid_x - 20, y2 + 5)
                
            elif measurement["type"] == "circle":
                center = measurement["center"]
                radius = measurement["radius"]
                
                # Draw circle with integer center and radius
                ellipse = self.scene.addEllipse(
                    center[0] - radius, center[1] - radius,
                    radius * 2, radius * 2, pen
                )
                
                # Draw center point
                brush = QBrush(color)
                self.scene.addEllipse(
                    center[0] - self.point_radius,
                    center[1] - self.point_radius,
                    self.point_radius * 2,
                    self.point_radius * 2,
                    pen, brush
                )
                
                # Draw info text in blue
                text1 = self.scene.addText(f"R: {measurement['radius']} px")
                text1.setDefaultTextColor(self.colors["text"])
                text1.setPos(center[0] - 50, center[1] - radius - 20)
                
                text2 = self.scene.addText(f"A: {measurement['area']} px²")
                text2.setDefaultTextColor(self.colors["text"])
                text2.setPos(center[0] - 50, center[1] - radius - 5)
        
        # Draw handles for selected measurement
        if self.selected_measurement:
            self.draw_handles(self.selected_measurement)
        
        # Restore the view state
        self.graphics_view.setTransform(transform)
        self.graphics_view.horizontalScrollBar().setValue(h_scroll)
        self.graphics_view.verticalScrollBar().setValue(v_scroll)
    
    def draw_handles(self, measurement):
        """Draw edit handles for selected measurement - simpler and more intuitive"""
        handle_pen = QPen(self.colors["handle"])
        handle_pen.setWidth(1)  # Thin handles for pixel precision
        handle_brush = QBrush(self.colors["handle"])
        handle_radius = self.handle_size
        
        if measurement["type"] == "point":
            x, y = measurement["x"], measurement["y"]
            # Small circle for point handle
            self.scene.addEllipse(
                x - handle_radius, y - handle_radius,
                handle_radius * 2, handle_radius * 2,
                handle_pen, handle_brush
            )
            
        elif measurement["type"] == "distance":
            points = measurement["points"]
            for i, (x, y) in enumerate(points):
                # Small circles for distance endpoints
                self.scene.addEllipse(
                    x - handle_radius, y - handle_radius,
                    handle_radius * 2, handle_radius * 2,
                    handle_pen, handle_brush
                )
                
        elif measurement["type"] == "rectangle":
            points = measurement["points"]
            x_min, y_min = points[0]
            x_max, y_max = points[1]
            
            # Draw handles at corners
            corners = [
                (x_min, y_min),
                (x_max, y_min),
                (x_max, y_max),
                (x_min, y_max)
            ]
            
            for x, y in corners:
                self.scene.addEllipse(
                    x - handle_radius, y - handle_radius,
                    handle_radius * 2, handle_radius * 2,
                    handle_pen, handle_brush
                )
            
            # Draw handles at edge midpoints
            mid_x = (x_min + x_max) / 2
            mid_y = (y_min + y_max) / 2
            
            edge_points = [
                (mid_x, y_min),    # top
                (x_max, mid_y),    # right
                (mid_x, y_max),    # bottom
                (x_min, mid_y)     # left
            ]
            
            for x, y in edge_points:
                # Smaller handles for edges
                self.scene.addEllipse(
                    x - handle_radius/2, y - handle_radius/2,
                    handle_radius, handle_radius,
                    handle_pen, handle_brush
                )
                
        elif measurement["type"] == "circle":
            center = measurement["center"]
            radius = measurement["radius"]
            
            # Center handle
            self.scene.addEllipse(
                center[0] - handle_radius, center[1] - handle_radius,
                handle_radius * 2, handle_radius * 2,
                handle_pen, handle_brush
            )
            
            # Handles at 4 cardinal points on circumference
            points = [
                (center[0] + radius, center[1]),  # right
                (center[0] - radius, center[1]),  # left
                (center[0], center[1] + radius),  # bottom
                (center[0], center[1] - radius)   # top
            ]
            
            for x, y in points:
                self.scene.addEllipse(
                    x - handle_radius, y - handle_radius,
                    handle_radius * 2, handle_radius * 2,
                    handle_pen, handle_brush
                )
    
    def update_measurement_list(self):
        """Update the measurements list widget"""
        self.list_measurements.clear()
        
        for measurement in self.measurements:
            if measurement["type"] == "point":
                text = f"Point {measurement['id']}: ({measurement['x']}, {measurement['y']})"
            elif measurement["type"] == "distance":
                text = f"Distance {measurement['id']}: {measurement['distance']:.1f} px"
            elif measurement["type"] == "rectangle":
                text = f"Rectangle {measurement['id']}: {measurement['width']}x{measurement['height']} px"
            elif measurement["type"] == "circle":
                text = f"Circle {measurement['id']}: R={measurement['radius']} px"
            
            self.list_measurements.addItem(text)
    
    def select_from_list(self, item):
        """Select measurement from list"""
        index = self.list_measurements.row(item)
        if index < len(self.measurements):
            self.selected_measurement = self.measurements[index]
            self.redraw_measurements()
    
    def deselect_all(self):
        """Deselect all measurements"""
        self.selected_measurement = None
        self.selected_point = None
        self.redraw_measurements()
    
    def delete_selected(self):
        """Delete selected measurement"""
        if self.selected_measurement:
            self.measurements.remove(self.selected_measurement)
            self.deselect_all()
            self.update_measurement_list()
            self.redraw_measurements()
    
    def clear_measurements(self):
        """Clear all measurements"""
        self.measurements.clear()
        self.deselect_all()
        self.update_measurement_list()
        self.redraw_measurements()
    
    def save_measurements(self):
        """Save measurements to JSON file"""
        if not self.measurements:
            QMessageBox.warning(self, "Warning", "No measurements to save")
            return
        
        file_path, _ = QFileDialog.getSaveFileName(
            self, "Save Measurements", "", "JSON files (*.json)"
        )
        
        if file_path:
            try:
                save_data = {
                    "measurements": self.measurements,
                    "settings": {
                        "line_width": self.line_width,
                        "point_radius": self.point_radius,
                        "pixel_snapping": self.chk_pixel_snap.isChecked()
                    }
                }
                
                with open(file_path, 'w') as f:
                    json.dump(save_data, f, indent=2)
                
                self.status_bar.showMessage("Measurements saved")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to save: {str(e)}")
    
    def load_measurements(self):
        """Load measurements from JSON file"""
        if not self.image_item:
            QMessageBox.warning(self, "Warning", "Please load an image first")
            return
        
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Load Measurements", "", "JSON files (*.json)"
        )
        
        if file_path:
            try:
                with open(file_path, 'r') as f:
                    save_data = json.load(f)
                
                self.measurements = save_data.get("measurements", [])
                
                # Load settings if available
                settings = save_data.get("settings", {})
                if settings:
                    self.line_width = settings.get("line_width", self.line_width)
                    self.point_radius = settings.get("point_radius", self.point_radius)
                    pixel_snapping = settings.get("pixel_snapping", True)
                    self.chk_pixel_snap.setChecked(pixel_snapping)
                    
                    # Update spin boxes
                    self.spin_line_width.setValue(self.line_width)
                    self.spin_point_radius.setValue(self.point_radius)
                
                self.update_measurement_list()
                self.deselect_all()
                self.redraw_measurements()
                
                self.status_bar.showMessage(f"Loaded {len(self.measurements)} measurements")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to load: {str(e)}")
    
    def export_image(self):
        """Export image with measurements"""
        if not self.image_item:
            QMessageBox.warning(self, "Warning", "No image to export")
            return
        
        file_path, _ = QFileDialog.getSaveFileName(
            self, "Export Image", "",
            "PNG files (*.png);;JPEG files (*.jpg);;All files (*.*)"
        )
        
        if file_path:
            try:
                # Create a QImage with the same size as the original
                result_image = QImage(self.original_image)
                painter = QPainter(result_image)
                painter.setRenderHint(QPainter.Antialiasing)
                
                # Draw measurements
                for measurement in self.measurements:
                    color = self.colors["line"]  # Use blue for all measurements
                    pen = QPen(color)
                    pen.setWidth(self.line_width)
                    painter.setPen(pen)
                    
                    if measurement["type"] == "point":
                        painter.setBrush(QBrush(color))
                        painter.drawEllipse(
                            QPointF(measurement["x"], measurement["y"]),
                            self.point_radius, self.point_radius
                        )
                        
                    elif measurement["type"] == "distance":
                        points = measurement["points"]
                        painter.drawLine(
                            QPointF(points[0][0], points[0][1]),
                            QPointF(points[1][0], points[1][1])
                        )
                        
                    elif measurement["type"] == "rectangle":
                        points = measurement["points"]
                        painter.drawRect(
                            QRectF(points[0][0], points[0][1],
                                  points[1][0] - points[0][0],
                                  points[1][1] - points[0][1])
                        )
                        
                    elif measurement["type"] == "circle":
                        center = measurement["center"]
                        radius = measurement["radius"]
                        painter.drawEllipse(
                            QPointF(center[0], center[1]),
                            radius, radius
                        )
                
                painter.end()
                result_image.save(file_path)
                
                self.status_bar.showMessage("Image exported")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to export: {str(e)}")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = FastImageMeasurementTool()
    window.show()
    sys.exit(app.exec_())