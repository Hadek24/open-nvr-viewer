main_windows_style = """
    QWidget#title_bar {
        background-color: #161B22;
        border-bottom: 1px solid #30363D;
    }
    
    QLabel#title_label {
        color: #E6EDF3;
        font-size: 13px;
        font-weight: 500;
    }
    
    QPushButton#title_button {
        background-color: transparent;
        color: #B8C2CC;
        border: none;
        font-size: 17px;
        font-weight: 600;
    }
    
    QPushButton#title_button:hover {
        background-color: #21262D;
        color: #FFFFFF;
    }
    
    QPushButton#close_button {
        background-color: transparent;
        color: #F85149;
        border: none;
        font-size: 20px;
        font-weight: 600;
    }
    
    QPushButton#close_button:hover {
        background-color: #F85149;
        color: #FFFFFF;
    }
    
    QMainWindow {
        background-color: #0D1117;
        color: #C9D1D9;
    }
    
    QTabWidget {
        background-color: #161B22;
    }
    
    QTabBar::tab {
        background-color: #161B22;
        color: #B8C2CC;
        padding: 8px 16px;
        border: 1px solid #30363D;
        border-bottom: none;
        font-weight: 500;
    }
    
    QTabBar::tab:selected {
        background-color: #0D1117;
        color: #E6EDF3;
        font-weight: 500;
    }
    
    QTabBar::tab:hover {
        background-color: #21262D;
        color: #C9D1D9;
    }
    
    QComboBox#grid_selector {
        background-color: #161B22;
        color: #C9D1D9;
        border: 1px solid #30363D;
        border-radius: 4px;
        padding: 5px 10px;
        combobox-popup: 0;
    }
    
    QComboBox#grid_selector:hover {
        background-color: #21262D;
        border-color: #8B949E;
    }

    QComboBox#grid_selector QComboBoxPrivateContainer {
        background-color: #161B22;
        border: 1px solid #30363D;
    }
    
    QComboBox#grid_selector QAbstractItemView {
        background-color: #161B22;
        color: #C9D1D9;
        border: none;
        outline: none;
        padding: 4px;
        selection-background-color: #1F6FEB;
        selection-color: #FFFFFF;
    }

    QComboBox#grid_selector QAbstractItemView::item {
        min-height: 14px;
        padding: 4px 10px;
        border-radius: 4px;
    }
    
    QComboBox#grid_selector:disabled {
        background-color: #21262D;
        color: #6E7681;
        border: 1px solid #30363D;
    }
    
    QWidget#status_bar {
        background-color: #161B22;
        border-top: 1px solid #30363D;
    }

    QLabel#status_indicator {
        color: #3FB950;
        font-size: 12px;
    }

    QLabel#status_label {
        color: #E6EDF3;
        font-size: 12px;
    }

    QLabel#active_profile_label {
    color: #E6EDF3;
    font-size: 12px;
    }

    QLabel#resource_label {
        color: #B8C2CC;
        font-size: 12px;
    }
"""

"""
#####################################
# Configuration tab                 #
#####################################
"""

# Configuration tab: general panels
configuration_panel_style = """
    QWidget#configuration_left {
        border: 1px solid white;
        border-radius: 6px;
    }
"""

configuration_scroll_area_style = """
    QScrollArea {
        border: 1px solid white;
        border-radius: 6px;
        background: transparent;
    }

    QScrollArea > QWidget > QWidget {
        background: transparent;
    }
"""

# Configuration tab: action buttons
configuration_action_button_style = """
    QPushButton {
        color: white;
        font-size: 13px;
        font-weight: bold;
        padding: 6px 12px;
        border: 1px solid #666666;
        border-radius: 4px;
        background-color: #333333;
    }

    QPushButton:hover {
        background-color: #444444;
        border: 1px solid #888888;
    }

    QPushButton:pressed {
        background-color: #555555;
    }
"""

configuration_menu_button_style = """
    QPushButton {
        color: white;
        font-size: 14px;
        font-weight: bold;
        text-align: left;
        padding: 8px 12px;
        border: 1px solid #666666;
        border-radius: 4px;
        background-color: #333333;
    }

    QPushButton:hover {
        background-color: #444444;
        border: 1px solid #888888;
    }

    QPushButton:pressed {
        background-color: #555555;
    }
"""

# Configuration tab: input fields
configuration_field_style = """
    QLineEdit {
        color: white;
        font-size: 14px;
        padding: 5px 8px;
        border: 1px solid #666666;
        border-radius: 4px;
        background-color: #333333;
    }

    QLineEdit:focus {
        border: 1px solid #888888;
    }
"""

# Configuration tab: editing profile indicator
configuration_editing_label_style = """
    font-weight: bold;
    color: #d97706;
"""

configuration_title_style = """
    QLabel {
        color: white;
        font-size: 18px;
        font-weight: bold;
        border: none;
    }
"""

"""
#####################################
# Configuration tab / NVR           #
#####################################
"""

configuration_section_title_style = """
    QLabel {
        color: white;
        font-size: 16px;
        font-weight: bold;
        border: none;
    }
"""

configuration_section_description_style = """
    QLabel {
        color: #CCCCCC;
        font-size: 13px;
        border: none;
    }
"""

configuration_subsection_title_style = """
    QLabel {
        color: white;
        font-size: 14px;
        font-weight: bold;
        border: none;
    }
"""

configuration_field_label_style = """
    QLabel {
        color: white;
        font-size: 14px;
        border: none;
    }
"""

configuration_separator_style = """
    QLabel {
        background-color: #555555;
        border: none;
    }
"""

configuration_status_found_style = """
    QLabel {
        color: #00FF00;
        font-size: 14px;
        font-weight: bold;
        border: none;
    }
"""

configuration_status_not_found_style = """
    QLabel {
        color: #F85149;
        font-size: 14px;
        font-weight: bold;
        border: none;
    }
"""

configuration_profile_list_style = """
    QListWidget {
        color: white;
        font-size: 14px;
        border: 1px solid #666666;
        border-radius: 4px;
        background-color: #333333;
        padding: 4px;
    }

    QListWidget::item {
        padding: 6px;
    }

    QListWidget::item:selected {
        background-color: #555555;
    }
"""

# ---------------------------------------------------------------------
# NVR connection test dialog styles
# ---------------------------------------------------------------------

connection_test_pending_style = """
    QLabel {
        color: #9CA3AF;
        border: none;
    }
"""

connection_test_success_style = """
    QLabel {
        color: #3FB950;
        border: none;
    }
"""

connection_test_failure_style = """
    QLabel {
        color: #F85149;
        border: none;
    }
"""

# Configuration tab: RTSP template table
rtsp_template_table_style = """
    QTableWidget {
        color: white;
        font-size: 13px;
        gridline-color: #666666;
        border: 1px solid #666666;
        border-radius: 4px;
        background-color: #333333;
        selection-background-color: #555555;
        selection-color: white;
    }

    QTableWidget::item {
        padding: 6px;
    }

    QHeaderView::section {
        color: white;
        font-weight: bold;
        padding: 6px;
        border: 1px solid #666666;
        background-color: #292929;
    }
""" 

# Application: Shared dialog style
application_dialog_style = """
    QDialog {
        background-color: #222831;
        color: #E6EDF3;
        border: 1px solid #3A424D;
    }

    QLabel {
        color: #E6EDF3;
        font-size: 13px;
        font-weight: 500;
        background: transparent;
    }

    QLabel#app_dialog_message {
        color: #E6EDF3;
        font-size: 13px;
        font-weight: 500;
    }

    QLabel#app_dialog_icon {
        background: transparent;
    }

    QCheckBox {
        color: #E6EDF3;
        spacing: 8px;
        font-weight: 500;
    }

    QCheckBox::indicator {
        width: 16px;
        height: 16px;
    }

    QCheckBox::indicator:unchecked {
        background-color: #161B22;
        border: 1px solid #484F58;
        border-radius: 3px;
    }

    QCheckBox::indicator:checked {
        background-color: #238636;
        border: 1px solid #2EA043;
        border-radius: 3px;
    }

    QDialogButtonBox QPushButton {
        color: #F0F3F6;
        font-size: 13px;
        font-weight: bold;
        padding: 6px 12px;
        border: 1px solid #666666;
        border-radius: 4px;
        background-color: #333333;
        min-width: 75px;
    }

    QDialogButtonBox QPushButton:hover {
        background-color: #444444;
        border: 1px solid #888888;
    }

    QDialogButtonBox QPushButton:pressed {
        background-color: #555555;
    }

    QWidget#app_dialog_title_bar {
        background-color: #1B222B;
        border-bottom: 1px solid #3A424D;
    }

    QLabel#app_dialog_title {
        color: #F0F3F6;
        font-size: 13px;
        font-weight: 600;
    }

    QPushButton#app_dialog_close_button {
        background-color: transparent;
        color: #F85149;
        border: none;
        font-size: 20px;
        font-weight: 600;
    }

    QPushButton#app_dialog_close_button:hover {
        background-color: #F85149;
        color: #FFFFFF;
    }
"""

# Configuration tab: Local users template table
local_user_field_style = """
    QLineEdit {
        color: white;
        font-size: 13px;
        padding: 7px 9px;
        border: 1px solid #666666;
        border-radius: 4px;
        background-color: #333333;
        selection-background-color: #1F6FEB;
        selection-color: #FFFFFF;
    }

    QLineEdit:focus {
        border: 1px solid #888888;
    }

    QLineEdit:disabled {
        color: #6E7681;
        background-color: #21262D;
    }
"""

local_user_combo_style = """
    QComboBox {
        color: white;
        font-size: 13px;
        padding: 7px 9px;
        border: 1px solid #666666;
        border-radius: 4px;
        background-color: #333333;
        combobox-popup: 0;
    }

    QComboBox:hover {
        border-color: #8B949E;
    }

    QComboBox:focus {
        border: 1px solid #888888;
    }

    QComboBox:disabled {
        color: #6E7681;
        background-color: #21262D;
    }

    QComboBoxPrivateContainer {
        background-color: #333333;
        border: 1px solid #666666;
    }

    QComboBox QAbstractItemView {
        color: white;
        background-color: #333333;
        border: none;
        outline: none;
        selection-color: #FFFFFF;
        selection-background-color: #555555;
    }
"""

"""
#####################################
# Login Window                      #
#####################################
"""
# Authentication dialogs: share the main window's dark GitHub-inspired palette.
auth_dialog_style = """
    QDialog {
        background-color: #0D1117;
        color: #E6EDF3;
        border: 1px solid #30363D;
    }
    QWidget#auth_title_bar {
        background-color: #161B22;
        border-bottom: 1px solid #30363D;
    }
    QLabel#auth_title_label {
        color: #E6EDF3;
        font-size: 12px;
        font-weight: 500;
    }
    QPushButton#auth_title_button {
        background-color: transparent;
        color: #B8C2CC;
        border: none;
        font-size: 18px;
        font-weight: 600;
    }
    QPushButton#auth_title_button:hover {
        background-color: #21262D;
        color: #FFFFFF;
    }
    QPushButton#auth_close_button {
        background-color: transparent;
        color: #F85149;
        border: none;
        font-size: 20px;
        font-weight: 600;
    }
    QPushButton#auth_close_button:hover {
        background-color: #F85149;
        color: #FFFFFF;
    }
    QWidget#auth_brand_panel {
        background-color: #161B22;
        border-right: 1px solid #30363D;
        min-width: 230px;
        max-width: 230px;
    }
    QLabel#auth_logo { min-height: 180px; }
    QLabel#auth_brand_title {
        color: #E6EDF3;
        font-size: 19px;
        font-weight: 600;
    }
    QLabel#auth_brand_subtitle {
        color: #8B949E;
        font-size: 11px;
    }
    QWidget#auth_content_panel { background-color: #0D1117; }
    QLabel {
        color: #E6EDF3;
    } 
    QLabel#auth_heading {
        color: #E6EDF3;
        font-size: 22px;
        font-weight: 600;
    }
    QLabel#auth_description {
        color: #8B949E;
        font-size: 12px;
    }
    QFormLayout QLabel {
        color: #C9D1D9;
        font-size: 12px;
    }
    QLineEdit {
        background-color: #161B22;
        color: #E6EDF3;
        border: 1px solid #30363D;
        border-radius: 5px;
        padding: 9px 10px;
        selection-background-color: #1F6FEB;
        min-height: 20px;
    }
    QLineEdit:focus { border: 1px solid #1F6FEB; }
    QCheckBox#auth_remember_checkbox {
        color: #C9D1D9;
        spacing: 8px;
        font-size: 12px;
    }
    QCheckBox#auth_remember_checkbox::indicator {
        width: 15px;
        height: 15px;
    }
    QPushButton#auth_primary_button, QPushButton#auth_secondary_button {
        min-width: 92px;
        padding: 8px 14px;
        border-radius: 5px;
        font-size: 12px;
        font-weight: 600;
    }
    QPushButton#auth_primary_button {
        background-color: #238636;
        color: #FFFFFF;
        border: 1px solid #2EA043;
    }
    QPushButton#auth_primary_button:hover { background-color: #2EA043; }
    QPushButton#auth_secondary_button {
        background-color: #21262D;
        color: #C9D1D9;
        border: 1px solid #30363D;
    }
    QPushButton#auth_secondary_button:hover {
        background-color: #30363D;
        border-color: #8B949E;
    }
    QLabel#auth_error_label {
        color: #F85149;
        font-size: 11px;
    }
"""
# ---------------------------------------------------------------------
# Main view: Drag & Drop styles
# ---------------------------------------------------------------------

drag_preview_size = (260, 160)

drag_preview_background = (25, 30, 38, 220)
drag_preview_overlay = (10, 14, 20, 75)
drag_preview_label_background = (15, 18, 24, 190)

drag_preview_text_color = (255, 255, 255)
drag_preview_border_color = (210, 65, 65)
drag_preview_border_width = 3

drag_preview_label_height = 30
drag_preview_font_family = "Arial"
drag_preview_font_size = 9

drag_target_indicator_style = """
    QWidget {
        background-color: transparent;
        border: 3px solid #22C55E;
    }
"""
