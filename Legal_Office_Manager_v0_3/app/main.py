# -*- coding: utf-8 -*-
import sys
import os
import sqlite3
import shutil
import subprocess
import json
from pathlib import Path

from PySide6.QtCore import Qt, QDate, QUrl, QThread, Signal, QPropertyAnimation, QEasingCurve, QSettings
from PySide6.QtGui import QPainter, QColor, QPen, QFont, QPalette, QDesktopServices, QPixmap, QIcon, QKeySequence, QShortcut, QRadialGradient
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QLineEdit, QFrame, QTableWidget,
    QTableWidgetItem, QMessageBox, QDialog, QFormLayout, QTextEdit,
    QHeaderView, QComboBox, QFileDialog, QDateEdit, QAbstractItemView,
    QSizePolicy, QStyle, QToolButton, QGraphicsOpacityEffect, QTabWidget, QSpinBox, QColorDialog, QFontComboBox
)

APP_TITLE = "إدارة مكتب المحاماة"  # ثابت للحفاظ على مسار قاعدة البيانات الحالية
PRODUCT_NAME = "ELWAHA Legal"
PUBLISHER_NAME = "ELWAHA Technology"
DATA_DIR = Path.home() / "Documents" / APP_TITLE
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "law_office.db"
FILES_DIR = DATA_DIR / "المستندات"
FILES_DIR.mkdir(exist_ok=True)

def asset_path(name):
    """Resolve bundled assets both in source mode and PyInstaller one-file mode."""
    bundle_root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    candidates = [
        bundle_root / "app" / "assets" / name,
        Path(__file__).resolve().parent / "assets" / name,
    ]
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    return str(candidates[0])


# قاعدة بيانات محلية مع علاقات واضحة تسمح بتوسيع النظام لاحقاً.
SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS clients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    file_number TEXT UNIQUE,
    full_name TEXT NOT NULL,
    phone TEXT DEFAULT '',
    national_id TEXT DEFAULT '',
    address TEXT DEFAULT '',
    notes TEXT DEFAULT '',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS cases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    case_number TEXT NOT NULL,
    case_year TEXT DEFAULT '',
    case_type TEXT DEFAULT '',
    court TEXT DEFAULT '',
    circuit TEXT DEFAULT '',
    status TEXT DEFAULT 'منظورة',
    client_id INTEGER,
    next_session TEXT DEFAULT '',
    notes TEXT DEFAULT '',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(client_id) REFERENCES clients(id) ON DELETE SET NULL
);
CREATE TABLE IF NOT EXISTS powers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    power_number TEXT DEFAULT '',
    power_type TEXT DEFAULT '',
    issue_date TEXT DEFAULT '',
    office TEXT DEFAULT '',
    client_id INTEGER,
    notes TEXT DEFAULT '',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(client_id) REFERENCES clients(id) ON DELETE SET NULL
);
CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    category TEXT DEFAULT '',
    file_path TEXT DEFAULT '',
    client_id INTEGER,
    case_id INTEGER,
    notes TEXT DEFAULT '',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(client_id) REFERENCES clients(id) ON DELETE SET NULL,
    FOREIGN KEY(case_id) REFERENCES cases(id) ON DELETE SET NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_date TEXT NOT NULL,
    session_time TEXT DEFAULT '',
    court TEXT DEFAULT '',
    details TEXT DEFAULT '',
    result TEXT DEFAULT '',
    case_id INTEGER,
    client_id INTEGER,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(case_id) REFERENCES cases(id) ON DELETE SET NULL,
    FOREIGN KEY(client_id) REFERENCES clients(id) ON DELETE SET NULL
);
CREATE TABLE IF NOT EXISTS finance (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    entry_date TEXT NOT NULL,
    entry_type TEXT NOT NULL,
    description TEXT DEFAULT '',
    amount REAL DEFAULT 0,
    client_id INTEGER,
    case_id INTEGER,
    notes TEXT DEFAULT '',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(client_id) REFERENCES clients(id) ON DELETE SET NULL,
    FOREIGN KEY(case_id) REFERENCES cases(id) ON DELETE SET NULL
);
"""

def connect():
    con = sqlite3.connect(str(DB_PATH))
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con

def initialize_db():
    con = connect()
    con.executescript(SCHEMA)
    con.commit()
    con.close()

def rows_for(table):
    con = connect()
    data = con.execute("SELECT id, full_name FROM clients ORDER BY full_name").fetchall() if table == "clients" else []
    con.close()
    return data

def client_choices():
    con = connect()
    data = con.execute("SELECT id, full_name FROM clients ORDER BY full_name").fetchall()
    con.close()
    return [(r["id"], r["full_name"]) for r in data]

def case_choices():
    con = connect()
    data = con.execute("""
        SELECT cases.id, cases.case_number || ' / ' || cases.case_year ||
        CASE WHEN clients.full_name IS NULL THEN '' ELSE ' — ' || clients.full_name END AS label
        FROM cases LEFT JOIN clients ON clients.id=cases.client_id
        ORDER BY cases.id DESC
    """).fetchall()
    con.close()
    return [(r["id"], r["label"]) for r in data]

class WatermarkPanel(QWidget):
    """خلفية قانونية تقنية هادئة مرسومة مباشرة لتبقى خفيفة وسريعة."""
    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        # Background follows the selected application theme.
        from PySide6.QtGui import QLinearGradient
        dark_mode = self.palette().color(self.backgroundRole()).lightness() < 128
        bg = QLinearGradient(0, 0, w, h)
        if dark_mode:
            bg.setColorAt(0, QColor('#17212D'))
            bg.setColorAt(0.55, QColor('#1B2938'))
            bg.setColorAt(1, QColor('#202F40'))
        else:
            bg.setColorAt(0, QColor('#FBFDFF'))
            bg.setColorAt(0.55, QColor('#F4FAFF'))
            bg.setColorAt(1, QColor('#EEF6FC'))
        p.fillRect(self.rect(), bg)

        # Subtle legal-tech circuit lines.
        circuit = QColor('#77BDEB'); circuit.setAlpha(25 if dark_mode else 18)
        node = QColor('#4DA9E6'); node.setAlpha(40 if dark_mode else 34)
        p.setPen(QPen(circuit, 3, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        for y, side in [(0.20, 1), (0.32, -1), (0.48, 1), (0.68, -1), (0.82, 1)]:
            yy = int(h*y)
            if side == 1:
                pts=[(0,yy),(int(w*.12),yy),(int(w*.16),yy+int(h*.06)),(int(w*.34),yy+int(h*.06))]
            else:
                pts=[(w,yy),(int(w*.88),yy),(int(w*.84),yy-int(h*.05)),(int(w*.66),yy-int(h*.05))]
            for a,b in zip(pts,pts[1:]): p.drawLine(a[0],a[1],b[0],b[1])
            p.setPen(QPen(node, 5, Qt.SolidLine, Qt.RoundCap))
            p.drawPoint(pts[1][0],pts[1][1]); p.drawPoint(pts[-1][0],pts[-1][1])
            p.setPen(QPen(circuit, 3, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        # نقاط ومسارات قصيرة موزعة في الخلفية
        p.setPen(Qt.NoPen); p.setBrush(node)
        for x,y,r in [(0.08,.15,5),(.22,.27,7),(.13,.74,6),(.34,.84,5),(.91,.18,6),(.82,.76,7),(.95,.55,5)]:
            p.drawEllipse(int(w*x)-r,int(h*y)-r,r*2,r*2)

        # الدائرة المركزية متعددة الحلقات
        cx, cy = int(w*.53), int(h*.52)
        radius = int(min(w,h)*.205)
        halo = QRadialGradient(cx,cy,radius*1.28)
        halo.setColorAt(0, QColor(255,255,255,245))
        halo.setColorAt(.72, QColor(220,242,255,42))
        halo.setColorAt(1, QColor(196,228,250,0))
        p.setBrush(halo); p.setPen(Qt.NoPen)
        p.drawEllipse(cx-int(radius*1.28),cy-int(radius*1.28),int(radius*2.56),int(radius*2.56))
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(83,174,226,14), 2)); p.drawEllipse(cx-radius,cy-radius,radius*2,radius*2)
        p.setPen(QPen(QColor(90,185,235,14), 2, Qt.DotLine)); p.drawEllipse(cx-int(radius*.88),cy-int(radius*.88),int(radius*1.76),int(radius*1.76))
        p.setPen(QPen(QColor(67,164,224,18), 5, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(cx-radius+7,cy-radius+7,2*radius-14,2*radius-14,25*16,62*16)
        p.drawArc(cx-radius+7,cy-radius+7,2*radius-14,2*radius-14,205*16,58*16)

        # كرة أرضية شفافة خلف الميزان
        globe_r=int(radius*.56)
        globe=QRadialGradient(cx-int(globe_r*.25),cy-int(globe_r*.25),globe_r*1.5)
        globe.setColorAt(0,QColor(255,255,255,215)); globe.setColorAt(1,QColor(104,188,232,45))
        p.setBrush(globe); p.setPen(QPen(QColor(110,183,224,65),1.5))
        p.drawEllipse(cx-globe_r,cy-globe_r,globe_r*2,globe_r*2)
        p.setBrush(Qt.NoBrush); p.setPen(QPen(QColor(100,174,218,55),1))
        p.drawEllipse(cx-int(globe_r*.52),cy-globe_r,int(globe_r*1.04),globe_r*2)
        p.drawLine(cx-globe_r,cy,cx+globe_r,cy)
        p.drawArc(cx-globe_r,cy-int(globe_r*.48),globe_r*2,int(globe_r*.96),0,180*16)
        p.drawArc(cx-globe_r,cy-int(globe_r*.48),globe_r*2,int(globe_r*.96),180*16,180*16)

        # ميزان العدالة الرئيسي
        scale=radius*.72
        ink=QColor(45,139,204,26)
        p.setPen(QPen(ink, max(4,int(radius*.025)), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawLine(cx, int(cy-scale*.78), cx, int(cy+scale*.62))
        p.drawLine(int(cx-scale*.52),int(cy-scale*.58),int(cx+scale*.52),int(cy-scale*.58))
        p.drawLine(cx,int(cy-scale*.78),int(cx-scale*.10),int(cy-scale*.60))
        p.drawLine(cx,int(cy-scale*.78),int(cx+scale*.10),int(cy-scale*.60))
        p.setPen(QPen(QColor(54,151,211,24),max(3,int(radius*.018)),Qt.SolidLine,Qt.RoundCap))
        for direction in (-1,1):
            bx=int(cx+direction*scale*.38); top=int(cy-scale*.56)
            p.drawLine(bx,top,bx-int(direction*scale*.17),int(cy+scale*.02))
            p.drawLine(bx,top,bx+int(direction*scale*.17),int(cy+scale*.02))
            p.drawArc(bx-int(scale*.22),int(cy-scale*.02),int(scale*.44),int(scale*.20),180*16,180*16)
        p.setPen(QPen(ink,max(4,int(radius*.025)),Qt.SolidLine,Qt.RoundCap))
        p.drawLine(int(cx-scale*.22),int(cy+scale*.62),int(cx+scale*.22),int(cy+scale*.62))
        p.drawLine(int(cx-scale*.31),int(cy+scale*.73),int(cx+scale*.31),int(cy+scale*.73))
        p.setBrush(QColor(255,255,255,155)); p.setPen(QPen(QColor(72,164,220,42),2))
        p.drawEllipse(cx-int(scale*.09),int(cy-scale*.87),int(scale*.18),int(scale*.18))

        # رموز دلالية مبسطة حول المدار: محكمة، هدف، درع، ملف، مطرقة، أشخاص، شريحة
        icon_color=QColor(48,151,211,20)
        p.setPen(QPen(icon_color,2.5,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin)); p.setBrush(Qt.NoBrush)
        positions=[(cx,cy-radius*.78,'court'),(cx+radius*.72,cy-radius*.30,'shield'),(cx+radius*.78,cy+radius*.42,'file'),(cx,cy+radius*.82,'people'),(cx-radius*.76,cy+radius*.36,'chip'),(cx-radius*.78,cy-radius*.20,'gavel'),(cx-radius*.42,cy-radius*.70,'target'),(cx+radius*.43,cy-radius*.70,'globe')]
        for x,y,kind in positions:
            x,y=int(x),int(y); rr=max(11,int(radius*.085))
            if kind=='court':
                p.drawLine(x-rr,y-rr//2,x,y-rr); p.drawLine(x,y-rr,x+rr,y-rr//2)
                p.drawLine(x-rr,y-rr//2,x+rr,y-rr//2); p.drawLine(x-rr,y+rr,x+rr,y+rr)
                for dx in (-rr*.55,0,rr*.55): p.drawLine(int(x+dx),y-rr//3,int(x+dx),y+rr*.7)
            elif kind=='shield':
                poly=[(x,y-rr),(x+rr*.8,y-rr*.55),(x+rr*.8,y+rr*.35),(x,y+rr),(x-rr*.8,y+rr*.35),(x-rr*.8,y-rr*.55)]
                from PySide6.QtGui import QPolygonF
                from PySide6.QtCore import QPointF
                p.drawPolygon(QPolygonF([QPointF(a,b) for a,b in poly])); p.drawLine(int(x-rr*.35),y,int(x-rr*.05),int(y+rr*.3)); p.drawLine(int(x-rr*.05),int(y+rr*.3),int(x+rr*.42),int(y-rr*.3))
            elif kind=='file':
                p.drawRect(int(x-rr*.65),int(y-rr),int(rr*1.3),int(rr*2)); p.drawLine(int(x-rr*.35),int(y-rr*.3),int(x+rr*.35),int(y-rr*.3)); p.drawLine(int(x-rr*.35),y,int(x+rr*.35),y)
            elif kind=='people':
                for dx in (-rr*.55,0,rr*.55): p.drawEllipse(int(x+dx-rr*.18),int(y-rr*.8),int(rr*.36),int(rr*.36)); p.drawArc(int(x+dx-rr*.38),int(y-rr*.25),int(rr*.76),int(rr),0,180*16)
            elif kind=='chip':
                p.drawRoundedRect(int(x-rr*.7),int(y-rr*.7),int(rr*1.4),int(rr*1.4),3,3)
                for d in (-.4,0,.4):
                    p.drawLine(int(x-rr),int(y+d*rr),int(x-rr*.7),int(y+d*rr)); p.drawLine(int(x+rr*.7),int(y+d*rr),int(x+rr),int(y+d*rr))
                    p.drawLine(int(x+d*rr),int(y-rr),int(x+d*rr),int(y-rr*.7)); p.drawLine(int(x+d*rr),int(y+rr*.7),int(x+d*rr),int(y+rr))
            elif kind=='gavel':
                p.drawLine(int(x-rr*.5),int(y-rr*.2),int(x+rr*.5),int(y+rr*.45)); p.drawLine(int(x-rr*.75),int(y-rr*.55),int(x-rr*.15),int(y+.05*rr)); p.drawLine(int(x+rr*.05),int(y-rr*.75),int(x+rr*.65),int(y-rr*.15)); p.drawLine(int(x-rr*.8),int(y+rr*.8),int(x+rr*.8),int(y+rr*.8))
            elif kind=='target':
                p.drawEllipse(int(x-rr),int(y-rr),rr*2,rr*2); p.drawEllipse(int(x-rr*.55),int(y-rr*.55),int(rr*1.1),int(rr*1.1)); p.drawLine(x,y,int(x+rr),int(y-rr))
            elif kind=='globe':
                p.drawEllipse(int(x-rr),int(y-rr),rr*2,rr*2); p.drawEllipse(int(x-rr*.45),int(y-rr),int(rr*.9),rr*2); p.drawLine(x-rr,y,x+rr,y)
        p.end()

class ClientDialog(QDialog):
    def __init__(self, parent=None, record=None):
        super().__init__(parent)
        self.setWindowTitle("بيانات الموكل")
        self.setLayoutDirection(Qt.RightToLeft)
        self.setMinimumWidth(470)
        form = QFormLayout(self)
        self.voice_workers = []
        self.name = QLineEdit()
        self.phone = QLineEdit()
        self.nid = QLineEdit()
        self.address = QLineEdit()
        self.notes = QTextEdit()
        self.notes.setFixedHeight(85)
        self.name.setPlaceholderText("اسم الموكل بالكامل")
        self.phone.setPlaceholderText("رقم الهاتف")
        self.nid.setPlaceholderText("الرقم القومي")
        self.address.setPlaceholderText("العنوان")
        self.notes.setPlaceholderText("ملاحظات تخص الموكل")
        for label, widget in [("اسم الموكل *", self.name), ("رقم الهاتف", self.phone), ("الرقم القومي", self.nid), ("العنوان", self.address), ("ملاحظات", self.notes)]:
            holder = QWidget()
            row = QHBoxLayout(holder)
            row.setContentsMargins(0, 0, 0, 0)
            row.addWidget(widget, 1)
            voice = QPushButton("إملاء صوتي")
            voice.setIcon(QApplication.style().standardIcon(QStyle.SP_MediaVolume))
            voice.clicked.connect(lambda checked=False, w=widget: self.start_voice(w))
            row.addWidget(voice)
            form.addRow(label, holder)
        save = QPushButton("حفظ البيانات")
        save.setObjectName("primary")
        save.clicked.connect(self.accept)
        form.addRow(save)
        if record:
            self.name.setText(record["full_name"] or "")
            self.phone.setText(record["phone"] or "")
            self.nid.setText(record["national_id"] or "")
            self.address.setText(record["address"] or "")
            self.notes.setPlainText(record["notes"] or "")

    def start_voice(self, widget):
        worker = ArabicSpeechWorker(self)
        self.voice_workers.append(worker)
        worker.recognized.connect(lambda text: self.apply_voice_text(widget, text))
        worker.failed.connect(lambda message: QMessageBox.warning(self, "الإملاء الصوتي", message))
        worker.start()

    def apply_voice_text(self, widget, text):
        if text.startswith("جارٍ الاستماع"):
            self.setWindowTitle("بيانات الموكل — " + text)
            return
        if isinstance(widget, QTextEdit):
            widget.setPlainText((widget.toPlainText().strip() + " " + text).strip())
        else:
            widget.setText((widget.text().strip() + " " + text).strip())
        self.setWindowTitle("بيانات الموكل — راجع النص قبل الحفظ")


class ArabicSpeechWorker(QThread):
    """Robust microphone capture with device/rate probing and Arabic online recognition."""
    recognized = Signal(str)
    failed = Signal(str)

    def run(self):
        try:
            # Import each audio dependency separately so the actual missing
            # module is reported (rather than a vague "audio libraries" error).
            try:
                import sounddevice as sd
            except Exception as exc:
                raise RuntimeError(
                    "تعذر تحميل مكتبة sounddevice أو محرك PortAudio.\n"
                    "أعد بناء النسخة باستخدام Build_OneFile_EXE.bat، "
                    "وتأكد من عدم حذف ملفات DLL من مجلد التشغيل المؤقت.\n"
                    f"التفاصيل: {type(exc).__name__}: {exc}"
                ) from exc
            try:
                import speech_recognition as sr
            except Exception as exc:
                raise RuntimeError(
                    "مكتبة SpeechRecognition غير موجودة أو تعذر تحميلها.\n"
                    f"التفاصيل: {type(exc).__name__}: {exc}"
                ) from exc
            try:
                import numpy as np
            except Exception as exc:
                raise RuntimeError(
                    "مكتبة NumPy غير موجودة أو تعذر تحميلها.\n"
                    f"التفاصيل: {type(exc).__name__}: {exc}"
                ) from exc

            # Resolve a real input device instead of assuming that 16 kHz is supported.
            try:
                default_device = sd.default.device[0]
            except Exception:
                default_device = None
            if default_device is None or int(default_device) < 0:
                devices = sd.query_devices()
                candidates = [i for i, item in enumerate(devices) if item.get("max_input_channels", 0) > 0]
                if not candidates:
                    raise RuntimeError("لم يتم العثور على ميكروفون متاح على هذا الجهاز.")
                device = candidates[0]
            else:
                device = int(default_device)

            info = sd.query_devices(device, "input")
            if info.get("max_input_channels", 0) < 1:
                raise RuntimeError("جهاز التسجيل الافتراضي لا يحتوي على مدخل صوت. اختر ميكروفونًا من إعدادات Windows.")

            preferred_rate = int(round(info.get("default_samplerate", 44100)))
            rates = []
            for rate in (preferred_rate, 48000, 44100, 32000, 22050, 16000):
                if rate not in rates:
                    rates.append(rate)
            sample_rate = None
            last_error = None
            for rate in rates:
                try:
                    sd.check_input_settings(device=device, channels=1, dtype="int16", samplerate=rate)
                    sample_rate = rate
                    break
                except Exception as exc:
                    last_error = exc
            if sample_rate is None:
                raise RuntimeError("الميكروفون موجود لكن إعدادات معدل التسجيل غير مدعومة. " + str(last_error))

            # Adaptive voice activity capture: retain a short pre-roll, stop shortly
            # after speech ends, and avoid uploading several seconds of silence.
            self.recognized.emit("جارٍ الاستماع... تحدث الآن، وسأتوقف تلقائيًا بعد انتهاء كلامك.")
            chunk_seconds = 0.16
            chunk_frames = max(1, int(sample_rate * chunk_seconds))
            chunks = []
            pre_roll = []
            silence_chunks = 0
            speech_started = False
            peak = 0
            noise_floor = 55.0
            max_chunks = int(15 / chunk_seconds)
            with sd.InputStream(device=device, samplerate=sample_rate, channels=1,
                                dtype="int16", blocksize=chunk_frames) as stream:
                for _ in range(max_chunks):
                    chunk, overflowed = stream.read(chunk_frames)
                    if chunk is None or len(chunk) == 0:
                        continue
                    level = float(np.sqrt(np.mean(chunk.astype(np.float32) ** 2)))
                    peak = max(peak, int(np.max(np.abs(chunk.astype(np.int32)))))
                    threshold = max(105.0, noise_floor * 2.25)
                    if not speech_started:
                        pre_roll.append(chunk.copy())
                        pre_roll = pre_roll[-5:]
                        if level > threshold:
                            speech_started = True
                            chunks.extend(pre_roll)
                    else:
                        chunks.append(chunk.copy())
                        if level < max(85.0, noise_floor * 1.65):
                            silence_chunks += 1
                        else:
                            silence_chunks = 0
                        if silence_chunks >= 7 and len(chunks) >= 9:
                            break
                    if not speech_started:
                        noise_floor = noise_floor * 0.92 + min(level, 500.0) * 0.08
            if not speech_started or not chunks:
                raise RuntimeError("لم ألتقط كلامًا واضحًا. تحقق من اختيار الميكروفون ومستوى صوته ثم حاول مجددًا.")
            audio = np.concatenate(chunks, axis=0)
            # Google recognition is quicker and lighter with a normalized 16 kHz stream.
            if sample_rate != 16000:
                old_x = np.arange(len(audio), dtype=np.float32)
                new_len = max(1, int(round(len(audio) * 16000.0 / sample_rate)))
                new_x = np.linspace(0, max(0, len(audio)-1), new_len, dtype=np.float32)
                audio = np.interp(new_x, old_x, audio[:, 0].astype(np.float32)).astype(np.int16).reshape(-1, 1)
                sample_rate = 16000
            if peak < 75:
                raise RuntimeError("مستوى صوت الميكروفون منخفض جدًا. ارفع مستوى الإدخال من إعدادات Windows.")

            recognizer = sr.Recognizer()
            recognizer.operation_timeout = 12
            recognizer.dynamic_energy_threshold = True
            audio_data = sr.AudioData(audio.tobytes(), sample_rate, 2)
            try:
                result = recognizer.recognize_google(audio_data, language="ar-EG").strip()
            except sr.UnknownValueError:
                raise RuntimeError("لم أتمكن من فهم الكلام. اقترب من الميكروفون وتحدث بوضوح ثم حاول مجددًا.")
            except sr.RequestError as exc:
                raise RuntimeError("تعذر الاتصال بخدمة التعرف على الكلام. تحقق من اتصال الإنترنت أو جدار الحماية.\n" + str(exc))
            if not result:
                raise RuntimeError("لم يتم التعرف على كلام واضح. حاول مرة أخرى.")
            self.recognized.emit(result)
        except ImportError as exc:
            missing = getattr(exc, "name", None) or "مكتبة غير معروفة"
            self.failed.emit(
                "تعذر تحميل إحدى مكتبات الصوت داخل البرنامج: " + str(missing) +
                "\nأعد بناء ملف EXE من النسخة v1.4، ثم اختبر الملف الجديد.\n" + str(exc)
            )
        except Exception as exc:
            self.failed.emit("تعذر تشغيل الإملاء الصوتي: " + str(exc))


class ClientProfileDialog(QDialog):
    """Modern unified client workspace; read-only and database-schema neutral."""
    def __init__(self, parent, client_id):
        super().__init__(parent)
        self.setWindowTitle("ملف الموكل | ELWAHA Legal")
        self.setWindowIcon(QIcon(asset_path("elwaha_legal.ico")))
        self.setLayoutDirection(Qt.RightToLeft)
        self.resize(1120, 740)
        self.setMinimumSize(900, 620)
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(13)
        con = connect()
        client = con.execute("SELECT * FROM clients WHERE id=?", (client_id,)).fetchone()
        if not client:
            con.close(); self.reject(); return

        hero = QFrame(); hero.setObjectName("clientHero")
        hero_layout = QVBoxLayout(hero); hero_layout.setContentsMargins(20, 16, 20, 16); hero_layout.setSpacing(7)
        brand_line = QLabel("ELWAHA LEGAL  /  مساحة الموكل")
        brand_line.setObjectName("clientEyebrow")
        title = QLabel(client["full_name"]); title.setObjectName("clientTitle")
        details = QLabel("رقم الملف: {}     •     الهاتف: {}     •     الرقم القومي: {}".format(client["file_number"] or "—", client["phone"] or "—", client["national_id"] or "—"))
        details.setObjectName("clientDetails")
        hero_layout.addWidget(brand_line); hero_layout.addWidget(title); hero_layout.addWidget(details)
        root.addWidget(hero)

        queries = [
            ("القضايا", "SELECT case_number,case_year,case_type,court,status,next_session FROM cases WHERE client_id=? ORDER BY id DESC", ["رقم القضية","السنة","النوع","المحكمة","الحالة","الجلسة القادمة"], QStyle.SP_FileDialogInfoView),
            ("الجلسات", "SELECT session_date,session_time,court,details,result FROM sessions WHERE client_id=? ORDER BY session_date DESC", ["التاريخ","الوقت","المحكمة","التفاصيل","النتيجة"], QStyle.SP_BrowserReload),
            ("التوكيلات", "SELECT power_number,power_type,issue_date,office FROM powers WHERE client_id=? ORDER BY id DESC", ["رقم التوكيل","النوع","التاريخ","مكتب التوثيق"], QStyle.SP_FileIcon),
            ("المستندات", "SELECT title,category,file_path,created_at FROM documents WHERE client_id=? ORDER BY id DESC", ["المستند","التصنيف","المسار","تاريخ الإضافة"], QStyle.SP_DirOpenIcon),
            ("الحسابات", "SELECT entry_date,entry_type,description,amount FROM finance WHERE client_id=? ORDER BY id DESC", ["التاريخ","نوع الحركة","البيان","المبلغ"], QStyle.SP_DriveHDIcon),
        ]
        tabs = QTabWidget(); tabs.setObjectName("clientTabs"); tabs.setDocumentMode(True)
        tabs.setMovable(False); tabs.setUsesScrollButtons(True)
        for tab_name, sql, headers, icon_type in queries:
            rows = con.execute(sql, (client_id,)).fetchall()
            page = QWidget(); page_layout = QVBoxLayout(page); page_layout.setContentsMargins(8, 12, 8, 8)
            hint = QLabel("{} مرتبطة بهذا الموكل".format(len(rows)))
            hint.setObjectName("tabHint"); page_layout.addWidget(hint)
            table = QTableWidget(len(rows), len(headers)); table.setObjectName("profileTable")
            table.setHorizontalHeaderLabels(headers)
            table.setEditTriggers(QAbstractItemView.NoEditTriggers)
            table.setSelectionBehavior(QAbstractItemView.SelectRows)
            table.setSelectionMode(QAbstractItemView.SingleSelection)
            table.setAlternatingRowColors(True); table.setShowGrid(False)
            table.verticalHeader().setVisible(False)
            table.verticalHeader().setDefaultSectionSize(42)
            table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
            table.setFocusPolicy(Qt.StrongFocus)
            for ri, row in enumerate(rows):
                for ci, value in enumerate(row):
                    if isinstance(value, float) and ci == len(headers)-1:
                        display = "{:,.2f} ج.م".format(value)
                    else:
                        display = str(value if value is not None else "—")
                    table.setItem(ri, ci, QTableWidgetItem(display))
            page_layout.addWidget(table, 1)
            if tab_name == "المستندات":
                actions = QHBoxLayout()
                open_file = QPushButton("فتح المستند")
                open_file.setObjectName("primary")
                open_file.setCursor(Qt.PointingHandCursor)
                open_folder = QPushButton("فتح مكان الملف")
                open_folder.setCursor(Qt.PointingHandCursor)
                open_file.clicked.connect(lambda checked=False, t=table: self.open_selected_document(t, False))
                open_folder.clicked.connect(lambda checked=False, t=table: self.open_selected_document(t, True))
                table.cellDoubleClicked.connect(lambda row, col, t=table: self.open_selected_document(t, False, row))
                actions.addWidget(open_file); actions.addWidget(open_folder); actions.addStretch()
                page_layout.addLayout(actions)
            tabs.addTab(page, QApplication.style().standardIcon(icon_type), "{}   ·   {}".format(tab_name, len(rows)))
        con.close()
        root.addWidget(tabs, 1)

        notes = QFrame(); notes.setObjectName("clientNotes")
        notes_layout = QVBoxLayout(notes); notes_layout.setContentsMargins(16, 10, 16, 10)
        notes_title = QLabel("ملاحظات الموكل"); notes_title.setObjectName("notesTitle")
        notes_text = QLabel(client["notes"] or "لا توجد ملاحظات مسجلة حتى الآن")
        notes_text.setObjectName("notesText"); notes_text.setWordWrap(True)
        notes_layout.addWidget(notes_title); notes_layout.addWidget(notes_text)
        root.addWidget(notes)
        close = QPushButton("إغلاق الملف"); close.setObjectName("profileClose")
        close.setCursor(Qt.PointingHandCursor); close.clicked.connect(self.accept); root.addWidget(close)
        self.setStyleSheet("""
            QDialog { background:#F3F7FC; }
            QFrame#clientHero { background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #102D4B,stop:1 #1C5278); border:1px solid #376786; border-radius:20px; }
            QLabel#clientEyebrow { color:#D8BD83; font-size:9pt; font-weight:800; letter-spacing:1px; }
            QLabel#clientTitle { color:#FFFFFF; font-size:23pt; font-weight:900; }
            QLabel#clientDetails { color:#DCEAF5; font-size:10pt; }
            QTabWidget#clientTabs::pane { background:rgba(255,255,255,225); border:1px solid #D9E5F0; border-radius:16px; top:-1px; }
            QTabBar::tab { background:rgba(226,235,245,190); color:#52677D; border:1px solid #DCE6F0; border-bottom:0; border-top-left-radius:12px; border-top-right-radius:12px; padding:12px 18px; margin-left:5px; min-width:105px; font-weight:800; }
            QTabBar::tab:selected { background:#FFFFFF; color:#153F60; border:1px solid #B8D2E6; border-bottom:3px solid #C5A568; }
            QTabBar::tab:hover:!selected { background:#F8FBFE; color:#153F60; }
            QLabel#tabHint { color:#70859A; padding:2px 5px 8px 5px; font-size:9pt; }
            QTableWidget#profileTable { background:rgba(255,255,255,245); alternate-background-color:#F5F9FD; border:1px solid #E2EAF2; border-radius:12px; gridline-color:transparent; selection-background-color:#DCECF8; selection-color:#153F60; }
            QHeaderView::section { background:#EAF2F9; color:#38536D; border:0; padding:12px 8px; font-weight:800; }
            QFrame#clientNotes { background:rgba(255,255,255,205); border:1px solid #DCE7F1; border-radius:14px; }
            QLabel#notesTitle { color:#173F60; font-weight:900; }
            QLabel#notesText { color:#64788D; }
            QPushButton#profileClose { background:#173F60; color:white; border:0; border-radius:12px; padding:12px; font-weight:800; }
            QPushButton#profileClose:hover { background:#245E88; }
        """)

    def open_selected_document(self, table, containing_folder=False, row=None):
        selected_row = table.currentRow() if row is None else row
        if selected_row < 0:
            QMessageBox.information(self, "فتح مستند", "اختر مستندًا أولاً.")
            return
        path_item = table.item(selected_row, 2)
        path_text = path_item.text().strip() if path_item else ""
        if not path_text or path_text == "—":
            QMessageBox.warning(self, "المستند غير متاح", "لا يوجد مسار محفوظ لهذا المستند.")
            return
        path = Path(path_text).expanduser()
        if not path.is_absolute():
            path = (FILES_DIR / path).resolve()
        if not path.exists():
            QMessageBox.warning(self, "الملف غير موجود", "تعذر العثور على الملف في المسار:\n" + str(path))
            return
        try:
            target = path.parent if containing_folder else path
            if os.name == "nt":
                os.startfile(str(target))
            else:
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(target)))
        except Exception as exc:
            QMessageBox.critical(self, "تعذر فتح الملف", str(exc))


class RecordDialog(QDialog):
    def __init__(self, parent, title, fields, record=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setLayoutDirection(Qt.RightToLeft)
        self.setMinimumWidth(500)
        self.widgets = {}
        self.voice_workers = []
        form = QFormLayout(self)
        for key, label, kind, options in fields:
            if kind == "text":
                widget = QLineEdit()
                widget.setPlaceholderText(label)
            elif kind == "memo":
                widget = QTextEdit()
                widget.setFixedHeight(78)
            elif kind == "date":
                widget = QDateEdit()
                widget.setCalendarPopup(True)
                widget.setDisplayFormat("yyyy-MM-dd")
                widget.setDate(QDate.currentDate())
            elif kind == "combo":
                widget = QComboBox()
                widget.addItem("— اختر —", None)
                for value, text in options:
                    widget.addItem(text, value)
            else:
                widget = QLineEdit()
            self.widgets[key] = widget
            if key == "file_path":
                holder = QWidget()
                row = QHBoxLayout(holder)
                row.setContentsMargins(0, 0, 0, 0)
                row.addWidget(widget, 1)
                browse = QPushButton("اختيار ملف")
                browse.setIcon(QApplication.style().standardIcon(QStyle.SP_DialogOpenButton))
                browse.clicked.connect(lambda checked=False, w=widget: self.choose_document(w))
                row.addWidget(browse)
                form.addRow(label, holder)
            elif kind in ("text", "memo"):
                holder = QWidget()
                row = QHBoxLayout(holder)
                row.setContentsMargins(0, 0, 0, 0)
                row.addWidget(widget, 1)
                voice = QPushButton("إملاء صوتي")
                voice.setIcon(QApplication.style().standardIcon(QStyle.SP_MediaVolume))
                voice.setToolTip("إملاء عربي عبر الإنترنت؛ يتطلب ميكروفونًا واتصالًا بالشبكة")
                voice.clicked.connect(lambda checked=False, w=widget: self.start_voice(w))
                row.addWidget(voice)
                form.addRow(label, holder)
            else:
                form.addRow(label, widget)
        save = QPushButton("حفظ البيانات")
        save.setIcon(QApplication.style().standardIcon(QStyle.SP_DialogSaveButton))
        save.setObjectName("primary")
        save.clicked.connect(self.accept)
        form.addRow(save)
        if record:
            for key, widget in self.widgets.items():
                value = record[key]
                if isinstance(widget, QComboBox):
                    idx = widget.findData(value)
                    if idx >= 0: widget.setCurrentIndex(idx)
                elif isinstance(widget, QDateEdit):
                    if value:
                        d = QDate.fromString(str(value), "yyyy-MM-dd")
                        if d.isValid(): widget.setDate(d)
                elif isinstance(widget, QTextEdit):
                    widget.setPlainText(str(value or ""))
                else:
                    widget.setText(str(value or ""))

    def start_voice(self, widget):
        worker = ArabicSpeechWorker(self)
        self.voice_workers.append(worker)
        worker.recognized.connect(lambda text: self.apply_voice_text(widget, text))
        worker.failed.connect(lambda message: QMessageBox.warning(self, "الإملاء الصوتي", message))
        worker.start()

    def apply_voice_text(self, widget, text):
        if text.startswith("جارٍ الاستماع"):
            self.setWindowTitle("بيانات السجل — " + text)
            return
        if isinstance(widget, QTextEdit):
            current = widget.toPlainText().strip()
            widget.setPlainText((current + " " + text).strip())
        else:
            current = widget.text().strip()
            widget.setText((current + " " + text).strip())
        self.setWindowTitle("بيانات السجل — راجع النص قبل الحفظ")

    def choose_document(self, widget):
        path, _ = QFileDialog.getOpenFileName(self, "اختيار مستند", str(Path.home()), "كل الملفات (*.*)")
        if path:
            widget.setText(path)

    def values(self):
        result = {}
        for key, widget in self.widgets.items():
            if isinstance(widget, QComboBox):
                result[key] = widget.currentData()
            elif isinstance(widget, QDateEdit):
                result[key] = widget.date().toString("yyyy-MM-dd")
            elif isinstance(widget, QTextEdit):
                result[key] = widget.toPlainText().strip()
            else:
                result[key] = widget.text().strip()
        return result

class AppearanceDialog(QDialog):
    """User-adjustable theme and typography settings, persisted between runs."""
    def __init__(self, parent, current):
        super().__init__(parent)
        self.setWindowTitle("إعدادات المظهر والخطوط")
        self.setMinimumWidth(440)
        self.setLayoutDirection(Qt.RightToLeft)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.theme = QComboBox(); self.theme.addItem("فاتح احترافي", "light"); self.theme.addItem("داكن مريح", "dark")
        self.theme.setCurrentIndex(max(0, self.theme.findData(current.get("theme", "light"))))
        self.font = QFontComboBox(); self.font.setCurrentFont(QFont(current.get("font", "Segoe UI")))
        self.size = QSpinBox(); self.size.setRange(9, 20); self.size.setSuffix(" نقطة"); self.size.setValue(int(current.get("font_size", 12)))
        self.color = QLineEdit(current.get("text_color", "#20364B")); self.color.setPlaceholderText("مثال: #20364B")
        choose = QPushButton("اختيار لون الخط")
        choose.clicked.connect(self.pick_color)
        color_row = QHBoxLayout(); color_row.addWidget(self.color, 1); color_row.addWidget(choose)
        form.addRow("الثيم", self.theme); form.addRow("نوع الخط", self.font); form.addRow("حجم الخط", self.size); form.addRow("لون الكتابة", color_row)
        layout.addLayout(form)
        hint = QLabel("سيتم حفظ الاختيارات وتطبيقها على واجهة البرنامج في الصفحات التالية وعند إعادة التشغيل.")
        hint.setWordWrap(True); hint.setStyleSheet("color:#71859A;padding:8px;")
        layout.addWidget(hint)
        buttons = QHBoxLayout(); save = QPushButton("حفظ وتطبيق"); save.setObjectName("primary"); cancel = QPushButton("إلغاء")
        save.clicked.connect(self.accept); cancel.clicked.connect(self.reject)
        buttons.addStretch(); buttons.addWidget(cancel); buttons.addWidget(save); layout.addLayout(buttons)

    def pick_color(self):
        color = QColorDialog.getColor(QColor(self.color.text()), self, "اختر لون النص")
        if color.isValid(): self.color.setText(color.name())

    def values(self):
        color = QColor(self.color.text().strip())
        return {"theme": self.theme.currentData(), "font": self.font.currentFont().family(),
                "font_size": self.size.value(), "text_color": color.name() if color.isValid() else "#20364B"}


class MainWindow(QMainWindow):
    CONFIG = {
        "الموكلون": {
            "table": "clients", "icon": "clients", "columns": [
                ("file_number", "رقم الملف"), ("first_case", "رقم القضية"), ("full_name", "اسم الموكل"),
                ("phone", "رقم الهاتف"), ("national_id", "الرقم القومي"), ("created_at", "تاريخ التسجيل")
            ], "search": ["full_name", "phone", "file_number", "national_id"]
        },
        "القضايا": {
            "table": "cases", "icon": "cases", "columns": [
                ("case_number", "رقم القضية"), ("case_year", "السنة"), ("case_type", "نوع القضية"),
                ("court", "المحكمة"), ("client_name", "الموكل"), ("status", "الحالة"), ("next_session", "الجلسة القادمة")
            ], "search": ["case_number", "case_year", "case_type", "court", "status"]
        },
        "التوكيلات": {
            "table": "powers", "icon": "powers", "columns": [
                ("power_number", "رقم التوكيل"), ("power_type", "نوع التوكيل"),
                ("issue_date", "تاريخ التوكيل"), ("office", "مكتب التوثيق"), ("client_name", "الموكل")
            ], "search": ["power_number", "power_type", "office"]
        },
        "المستندات": {
            "table": "documents", "icon": "documents", "columns": [
                ("title", "اسم المستند"), ("category", "التصنيف"), ("client_name", "الموكل"),
                ("case_label", "القضية"), ("created_at", "تاريخ الإضافة")
            ], "search": ["title", "category", "file_path"]
        },
        "الجلسات": {
            "table": "sessions", "icon": "sessions", "columns": [
                ("session_date", "التاريخ"), ("session_time", "الوقت"), ("court", "المحكمة"),
                ("client_name", "الموكل"), ("case_label", "القضية"), ("result", "النتيجة")
            ], "search": ["session_date", "court", "details", "result"]
        },
        "الحسابات": {
            "table": "finance", "icon": "finance", "columns": [
                ("entry_date", "التاريخ"), ("entry_type", "نوع الحركة"), ("description", "البيان"),
                ("amount", "المبلغ"), ("client_name", "الموكل")
            ], "search": ["entry_date", "entry_type", "description", "notes"]
        }
    }

    ICONS = {
        "الرئيسية": QStyle.SP_ComputerIcon,
        "الموكلون": QStyle.SP_FileDialogInfoView,
        "القضايا": QStyle.SP_FileDialogDetailedView,
        "التوكيلات": QStyle.SP_FileIcon,
        "المستندات": QStyle.SP_DirOpenIcon,
        "الجلسات": QStyle.SP_FileDialogContentsView,
        "الحسابات": QStyle.SP_DriveHDIcon,
    }

    def standard_icon(self, key):
        return QApplication.style().standardIcon(self.ICONS.get(key, QStyle.SP_FileIcon))

    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{PRODUCT_NAME} | {APP_TITLE}")
        self.setWindowIcon(QIcon(asset_path("elwaha_legal.ico")))
        self.resize(1240, 790)
        self.setMinimumSize(980, 650)
        self.settings = QSettings("ELWAHA Technology", "ELWAHA Legal")
        self.appearance = {"theme": self.settings.value("appearance/theme", "light"), "font": self.settings.value("appearance/font", "Segoe UI"), "font_size": int(self.settings.value("appearance/font_size", 12)), "text_color": self.settings.value("appearance/text_color", "#20364B")}
        self.setLayoutDirection(Qt.RightToLeft)
        self.setStyleSheet("""
            QWidget { font-family: 'Segoe UI'; font-size: 11pt; font-weight: 600; color: #20364B; }
            QToolTip { background:#102A43; color:#FFFFFF; border:1px solid #C5A568; padding:8px 11px; border-radius:8px; font-size:10pt; }
            QMainWindow { background:#EEF4FA; }
            QFrame#sidebar { background:rgba(255,255,255,248); border-left:1px solid #D7E3EF; }
            QPushButton#collapseNav { background:#F4F8FC; color:#28577B; border:1px solid #D9E5F0; border-radius:11px; padding:9px; font-size:10pt; }
            QPushButton#collapseNav:hover { background:#E7F1F9; border-color:#AFC9DF; }
            QLabel#brand { color:#102D4B; font-size:20pt; font-weight:900; }
            QLabel#muted { color:#71859A; }
            QPushButton { background:rgba(255,255,255,238); color:#29445D; border:1px solid #D8E4EF; border-radius:13px; padding:11px 16px; font-weight:700; }
            QPushButton:hover { background:#F8FBFE; border-color:#B8CFE2; color:#143E60; }
            QPushButton:pressed { background:#E8F1F8; }
            QPushButton#primary { background:#17496D; color:#FFFFFF; border:1px solid #17496D; font-weight:800; }
            QPushButton#primary:hover { background:#103956; border-color:#103956; }
            QPushButton#danger { background:#FFF9F9; color:#A73542; border-color:#E9C9CE; }
            QPushButton#nav { text-align:right; border:1px solid transparent; border-radius:12px; padding:13px 14px; color:#526A80; font-size:11pt; font-weight:700; min-height:24px; }
            QPushButton#nav:hover { background:#F0F6FB; color:#173F60; border-color:#E0EAF2; }
            QPushButton#nav[selected="true"] { background:#EAF2F8; color:#123F61; font-weight:900; border:1px solid #D5E3EF; border-right:4px solid #B8944F; }
            QLineEdit, QTextEdit, QComboBox, QDateEdit { background:#FFFFFF; color:#20364B; border:1px solid #D5E1EC; border-radius:12px; padding:11px 13px; min-height:23px; selection-background-color:#CFE4F5; }
            QLineEdit:focus, QTextEdit:focus, QComboBox:focus, QDateEdit:focus { border:1px solid #6EA7D1; background:#FFFFFF; }
            QTableWidget { color:#233B52; font-size:10.5pt; alternate-background-color:#F6F9FC; background:#FFFFFF; border:1px solid #DCE6EF; border-radius:15px; gridline-color:#EDF2F6; selection-background-color:#DCECF8; selection-color:#123B5A; }
            QHeaderView::section { background:#EAF1F7; padding:13px 9px; border:0; font-weight:800; color:#38556F; }
            QLabel#pageTitle { font-size:27pt; font-weight:900; color:#102D4B; }
            QLabel#metric { background:rgba(255,255,255,245); border:1px solid #D9E5EF; border-radius:19px; padding:17px; }
        """)
        self._base_window_stylesheet = self.styleSheet()
        self.current_section = "الرئيسية"
        self.nav_buttons = {}
        self.tables = {}
        self.sidebar_expanded = True
        self._page_animation = None
        root = QWidget()
        root.setObjectName("root")
        root_layout = QHBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)
        self.setCentralWidget(root)

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        self.sidebar = sidebar
        sidebar.setFixedWidth(252)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(16, 22, 16, 18)
        side.setSpacing(7)
        logo = QLabel("ELWAHA")
        self.logo_label = logo
        logo.setAlignment(Qt.AlignCenter)
        logo.setStyleSheet("font-size:22pt; letter-spacing:2px; font-weight:900; color:#D5B36A; background:#102D4B; border:1px solid #294B68; border-radius:16px; padding:8px;")
        logo.setFixedHeight(78)
        side.addWidget(logo)
        brand = QLabel("LEGAL OFFICE")
        self.brand_label = brand
        brand.setObjectName("brand")
        brand.setAlignment(Qt.AlignCenter)
        side.addWidget(brand)
        subtitle = QLabel("إدارة مكتب المحاماة")
        self.subtitle_label = subtitle
        subtitle.setObjectName("muted")
        subtitle.setAlignment(Qt.AlignCenter)
        side.addWidget(subtitle)
        side.addSpacing(10)
        collapse = QPushButton("طي القائمة")
        collapse.setObjectName("collapseNav")
        collapse.setCursor(Qt.PointingHandCursor)
        collapse.clicked.connect(self.toggle_sidebar)
        side.addWidget(collapse)
        self.collapse_button = collapse
        side.addSpacing(10)
        nav_items = ["الرئيسية", "الموكلون", "القضايا", "التوكيلات", "المستندات", "الجلسات", "الحسابات"]
        for name in nav_items:
            button = QPushButton(name)
            button.setIcon(self.standard_icon(name))
            button.setObjectName("nav")
            button.setCursor(Qt.PointingHandCursor)
            button.clicked.connect(lambda checked=False, n=name: self.navigate(n))
            self.nav_buttons[name] = button
            side.addWidget(button)
        side.addStretch()
        footer = QLabel("ELWAHA Technology  •  إصدار مكتبي")
        self.footer_label = footer
        footer.setObjectName("muted")
        footer.setAlignment(Qt.AlignCenter)
        side.addWidget(footer)
        root_layout.addWidget(sidebar)

        self.stack = QTabWidget()
        self.stack.setObjectName("mainWorkspace")
        self.stack.setDocumentMode(True)
        self.stack.setMovable(True)
        self.stack.setUsesScrollButtons(True)
        self.stack.setTabsClosable(False)
        self.stack.setLayoutDirection(Qt.RightToLeft)
        self.stack.setStyleSheet("""
            QTabWidget#mainWorkspace::pane { background:#EEF4FA; border:0; }
            QTabBar::tab { background:#E5EDF5; color:#526A80; border:1px solid #D6E2ED;
                border-bottom:0; border-top-left-radius:10px; border-top-right-radius:10px;
                padding:10px 17px; margin-left:4px; min-width:92px; font-weight:800; }
            QTabBar::tab:selected { background:#FFFFFF; color:#153F60; border-color:#C8D9E8;
                border-bottom:3px solid #B8944F; }
            QTabBar::tab:hover:!selected { background:#F7FAFD; color:#173F60; }
        """)
        workspace = QWidget(); workspace_layout = QVBoxLayout(workspace)
        workspace_layout.setContentsMargins(12, 10, 12, 10); workspace_layout.setSpacing(8)
        global_bar = QHBoxLayout(); global_bar.addStretch()
        self.notification_button = QToolButton(); self.notification_button.setText("التنبيهات • 0"); self.notification_button.setMinimumHeight(42); self.notification_button.setCursor(Qt.PointingHandCursor); self.notification_button.clicked.connect(self.show_notifications)
        global_bar.addWidget(self.notification_button)
        self.global_voice_button = QToolButton(); self.global_voice_button.setText("🎙 المساعد الصوتي")
        self.global_voice_button.setMinimumHeight(42); self.global_voice_button.setCursor(Qt.PointingHandCursor)
        self.global_voice_button.clicked.connect(self.start_voice_command)
        self.appearance_button = QToolButton(); self.appearance_button.setText("⚙ المظهر والخطوط")
        self.appearance_button.setMinimumHeight(42); self.appearance_button.setCursor(Qt.PointingHandCursor)
        self.appearance_button.clicked.connect(self.open_appearance_settings)
        global_bar.addWidget(self.global_voice_button); global_bar.addWidget(self.appearance_button)
        workspace_layout.addLayout(global_bar); workspace_layout.addWidget(self.stack, 1)
        root_layout.addWidget(workspace, 1)
        self._base_stack_stylesheet = self.stack.styleSheet()
        self.pages = {}
        self.pages["الرئيسية"] = self.build_dashboard()
        for name in self.CONFIG:
            self.pages[name] = self.build_entity_page(name)
        for page_name, page in self.pages.items():
            self.stack.addTab(page, self.standard_icon(page_name), page_name)
        self.stack.currentChanged.connect(self._workspace_tab_changed)
        self.navigate("الرئيسية")
        self.refresh_all()
        self.apply_appearance()
        QShortcut(QKeySequence("Ctrl+1"), self, activated=lambda: self.navigate("الرئيسية"))
        QShortcut(QKeySequence("Ctrl+2"), self, activated=lambda: self.navigate("الموكلون"))
        QShortcut(QKeySequence("Ctrl+3"), self, activated=lambda: self.navigate("القضايا"))
        QShortcut(QKeySequence("Ctrl+4"), self, activated=lambda: self.navigate("الجلسات"))
        QShortcut(QKeySequence("Ctrl+5"), self, activated=lambda: self.navigate("المستندات"))
        QShortcut(QKeySequence("Ctrl+6"), self, activated=lambda: self.navigate("الحسابات"))
        QShortcut(QKeySequence("Ctrl+B"), self, activated=self.toggle_sidebar)

    def open_appearance_settings(self):
        dialog = AppearanceDialog(self, self.appearance)
        if dialog.exec() == QDialog.Accepted:
            self.appearance = dialog.values()
            for key, value in self.appearance.items():
                self.settings.setValue("appearance/" + key, value)
            self.apply_appearance()

    def apply_appearance(self):
        dark = self.appearance.get("theme") == "dark"
        # Restrained legal-office palette: deep navy, muted blue, warm brass accent.
        if dark:
            c = {"bg":"#151F2B", "surface":"#202D3B", "surface2":"#263647", "text":"#E8EEF5", "muted":"#A5B4C4", "border":"#394B5E", "accent":"#78A9D1", "accent_hover":"#8DB9DC", "selected":"#30475D", "gold":"#C6A66A", "input":"#1B2937", "table_alt":"#243444"}
        else:
            c = {"bg":"#F3F6FA", "surface":"#FFFFFF", "surface2":"#EAF0F6", "text":"#1D3045", "muted":"#687C91", "border":"#D7E0E9", "accent":"#24577D", "accent_hover":"#1B4566", "selected":"#E5EFF7", "gold":"#A98549", "input":"#FFFFFF", "table_alt":"#F6F8FB"}
        # Custom text color is optional, but reject low-contrast values for the active theme.
        chosen = QColor(self.appearance.get("text_color", c["text"]))
        if chosen.isValid() and ((dark and chosen.lightness() < 105) or (not dark and chosen.lightness() > 220)):
            self.appearance["text_color"] = c["text"]
            self.settings.setValue("appearance/text_color", c["text"])
        text = self.appearance.get("text_color", c["text"])
        font = QFont(self.appearance.get("font", "Segoe UI"), int(self.appearance.get("font_size", 12)))
        font.setWeight(QFont.Weight.Medium)
        app = QApplication.instance()
        app.setFont(font)
        palette = app.palette()
        for role, value in ((QPalette.ColorRole.Window,c["bg"]),(QPalette.ColorRole.Base,c["surface"]),
                            (QPalette.ColorRole.AlternateBase,c["table_alt"]),(QPalette.ColorRole.Text,text),
                            (QPalette.ColorRole.WindowText,text),(QPalette.ColorRole.ButtonText,text),
                            (QPalette.ColorRole.Highlight,c["accent"]),(QPalette.ColorRole.HighlightedText,"#FFFFFF")):
            palette.setColor(role, QColor(value))
        app.setPalette(palette)
        self.setStyleSheet(f"""
            QWidget {{ font-family:'{font.family()}'; font-size:{font.pointSize()}pt; color:{text}; }}
            QMainWindow, QDialog {{ background:{c['bg']}; }}
            QFrame#sidebar {{ background:{c['surface']}; border-left:1px solid {c['border']}; }}
            QLabel#brand {{ color:{text}; font-size:19pt; font-weight:900; }}
            QLabel#muted {{ color:{c['muted']}; }}
            QLabel#pageTitle {{ color:{text}; font-size:25pt; font-weight:900; padding:2px 0; }}
            QToolTip {{ background:{c['surface2']}; color:{text}; border:1px solid {c['border']}; padding:7px 10px; }}
            QPushButton {{ background:{c['surface']}; color:{text}; border:1px solid {c['border']}; border-radius:9px; padding:9px 14px; font-weight:650; }}
            QPushButton:hover {{ background:{c['surface2']}; border-color:{c['accent']}; }}
            QPushButton:pressed {{ background:{c['selected']}; }}
            QPushButton#primary {{ background:{c['accent']}; color:#FFFFFF; border:1px solid {c['accent']}; font-weight:800; }}
            QPushButton#primary:hover {{ background:{c['accent_hover']}; }}
            QPushButton#danger {{ background:{c['surface']}; color:#B64B55; border:1px solid #D9AEB3; }}
            QPushButton#nav {{ background:transparent; color:{c['muted']}; text-align:right; border:1px solid transparent; border-radius:9px; padding:12px 13px; font-weight:700; }}
            QPushButton#nav:hover {{ background:{c['surface2']}; color:{text}; }}
            QPushButton#nav[selected="true"] {{ background:{c['selected']}; color:{text}; border:1px solid {c['border']}; border-right:4px solid {c['gold']}; font-weight:850; }}
            QPushButton#collapseNav {{ background:{c['surface2']}; color:{c['accent']}; border:1px solid {c['border']}; border-radius:9px; padding:8px; }}
            QLineEdit, QTextEdit, QComboBox, QDateEdit, QSpinBox {{ background:{c['input']}; color:{text}; border:1px solid {c['border']}; border-radius:8px; padding:9px 11px; selection-background-color:{c['accent']}; selection-color:#FFFFFF; }}
            QLineEdit:focus, QTextEdit:focus, QComboBox:focus, QDateEdit:focus, QSpinBox:focus {{ border:1px solid {c['accent']}; }}
            QTableWidget {{ background:{c['surface']}; color:{text}; alternate-background-color:{c['table_alt']}; border:1px solid {c['border']}; border-radius:10px; gridline-color:{c['border']}; selection-background-color:{c['selected']}; selection-color:{text}; }}
            QHeaderView::section {{ background:{c['surface2']}; color:{text}; border:0; border-bottom:1px solid {c['border']}; padding:11px 8px; font-weight:800; }}
            QTabWidget#mainWorkspace::pane {{ background:{c['bg']}; border:0; }}
            QTabBar::tab {{ background:{c['surface2']}; color:{c['muted']}; border:1px solid {c['border']}; border-bottom:0; border-top-left-radius:8px; border-top-right-radius:8px; padding:9px 15px; margin-left:3px; min-width:85px; font-weight:750; }}
            QTabBar::tab:selected {{ background:{c['surface']}; color:{text}; border-bottom:3px solid {c['gold']}; }}
            QTabBar::tab:hover:!selected {{ color:{text}; }}
            QToolButton {{ background:{c['surface2']}; color:{text}; border:1px solid {c['border']}; border-radius:9px; padding:8px 13px; font-weight:750; }}
            QToolButton:hover {{ border-color:{c['accent']}; background:{c['selected']}; }}
            QFrame#metric {{ background:{c['surface']}; border:1px solid {c['border']}; border-radius:13px; }}
        """)
        self._base_window_stylesheet = self.styleSheet()
        self.stack.setStyleSheet(f"QTabWidget#mainWorkspace::pane{{background:{c['bg']};border:0;}} QTabBar::tab{{background:{c['surface2']};color:{c['muted']};border:1px solid {c['border']};border-bottom:0;border-top-left-radius:8px;border-top-right-radius:8px;padding:9px 15px;margin-left:3px;min-width:85px;font-weight:750;}} QTabBar::tab:selected{{background:{c['surface']};color:{text};border-bottom:3px solid {c['gold']};}}")
        self.global_voice_button.setStyleSheet(f"QToolButton{{background:{c['accent']};color:#FFFFFF;border:1px solid {c['accent']};border-radius:9px;padding:9px 15px;font-weight:850;}} QToolButton:hover{{background:{c['accent_hover']};}}")
        self.appearance_button.setStyleSheet(f"QToolButton{{background:{c['surface2']};color:{text};border:1px solid {c['border']};border-radius:9px;padding:9px 15px;font-weight:750;}} QToolButton:hover{{border-color:{c['accent']};}}")
        self.notification_button.setStyleSheet(f"QToolButton{{background:{c['surface']};color:{text};border:1px solid {c['border']};border-radius:9px;padding:9px 15px;font-weight:750;}} QToolButton:hover{{background:{c['surface2']};}}")
        self.logo_label.setStyleSheet(f"font-size:22pt;letter-spacing:2px;font-weight:900;color:#D8C08F;background:#172F47;border:1px solid #36516A;border-radius:12px;padding:8px;")

    def make_canvas(self):
        panel = WatermarkPanel()
        panel.setAttribute(Qt.WA_StyledBackground, True)
        panel.setStyleSheet("background:transparent;")
        return panel, QVBoxLayout(panel)

    def page_header(self, layout, title, subtitle):
        top = QHBoxLayout()
        text_col = QVBoxLayout()
        title_label = QLabel(title)
        title_label.setObjectName("pageTitle")
        text_col.addWidget(title_label)
        sub = QLabel(subtitle)
        sub.setObjectName("muted")
        text_col.addWidget(sub)
        top.addLayout(text_col)
        top.addStretch()
        layout.addLayout(top)
        crumb = QLabel("مساحة العمل  /  " + title)
        crumb.setStyleSheet("color:#8192A5;font-size:9pt;font-weight:600;padding-top:2px;padding-bottom:3px;")
        layout.addWidget(crumb)

    def build_dashboard(self):
        panel, lay = self.make_canvas()
        lay.setContentsMargins(30, 26, 30, 28)
        lay.setSpacing(18)
        self.page_header(lay, "أهلاً بك في مكتبك", "كل ملفات المكتب ومواعيده في مكان واحد.")
        cards = QHBoxLayout()
        self.metric_clients = self.metric_card("م", "الموكلون", "0")
        self.metric_cases = self.metric_card("ق", "القضايا", "0")
        self.metric_sessions = self.metric_card("ج", "جلسات اليوم", "0")
        self.metric_powers = self.metric_card("ت", "التوكيلات", "0")
        for card in [self.metric_clients, self.metric_cases, self.metric_sessions, self.metric_powers]:
            cards.addWidget(card)
        lay.addLayout(cards)
        label = QLabel("ابدأ عملك")
        label.setStyleSheet("font-size:18pt; font-weight:900; color:#163E5D; padding:5px 2px;")
        lay.addWidget(label)
        quick = QHBoxLayout()
        for title, symbol, action in [
            ("إضافة موكل", "＋", lambda: self.add_record("الموكلون")),
            ("إضافة قضية", "＋", lambda: self.add_record("القضايا")),
            ("تسجيل جلسة", "＋", lambda: self.add_record("الجلسات")),
            ("إضافة مستند", "＋", lambda: self.add_record("المستندات"))
        ]:
            b = QPushButton(title)
            b.setIcon(QApplication.style().standardIcon(QStyle.SP_FileDialogNewFolder))
            b.setObjectName("primary" if title == "إضافة موكل" else "")
            b.setMinimumHeight(54)
            b.clicked.connect(action)
            quick.addWidget(b)
        lay.addLayout(quick)
        recent_title = QLabel("آخر الموكلين المضافين")
        recent_title.setStyleSheet("font-size:17pt; font-weight:900; color:#163E5D; padding-top:8px;")
        lay.addWidget(recent_title)
        self.recent_table = QTableWidget(0, 4)
        self.recent_table.setHorizontalHeaderLabels(["رقم الملف", "رقم القضية", "اسم الموكل", "رقم الهاتف"])
        self.prepare_table(self.recent_table)
        self.recent_table.setMaximumHeight(220)
        lay.addWidget(self.recent_table)
        lay.addStretch()
        return panel

    def metric_card(self, symbol, title, value):
        frame = QFrame()
        frame.setObjectName("metric")
        layout = QVBoxLayout(frame)
        top = QHBoxLayout()
        ico = QLabel(symbol)
        ico.setStyleSheet("font-size:20pt; color:#B18B45;")
        top.addWidget(ico)
        name = QLabel(title)
        name.setStyleSheet("color:#6F8296; font-weight:600;")
        top.addWidget(name)
        top.addStretch()
        layout.addLayout(top)
        number = QLabel(value)
        number.setStyleSheet("font-size:22pt; font-weight:700; color:#102D4B;")
        layout.addWidget(number)
        frame.value_label = number
        frame.setMinimumHeight(122)
        frame.setStyleSheet("QFrame#metric { background:rgba(255,255,255,248); border:1px solid #D7E4EF; border-radius:20px; }")
        return frame

    def prepare_table(self, table):
        table.setAlternatingRowColors(True)
        table.verticalHeader().setDefaultSectionSize(42)
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        table.setSelectionMode(QAbstractItemView.SingleSelection)
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.verticalHeader().setVisible(False)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.setSortingEnabled(True)

    def build_entity_page(self, section):
        cfg = self.CONFIG[section]
        panel, lay = self.make_canvas()
        lay.setContentsMargins(30, 26, 30, 28)
        lay.setSpacing(15)
        self.page_header(lay, section, "ابحث في السجلات، وأضف أو عدّل البيانات بسهولة.")
        actions = QHBoxLayout()
        search = QLineEdit()
        search.setPlaceholderText("ابحث هنا...")
        search.textChanged.connect(lambda text, s=section: self.load_table(s))
        add = QPushButton("إضافة جديد")
        add.setIcon(QApplication.style().standardIcon(QStyle.SP_FileDialogNewFolder))
        add.setObjectName("primary")
        add.clicked.connect(lambda checked=False, s=section: self.add_record(s))
        edit = QPushButton("تعديل")
        edit.setIcon(QApplication.style().standardIcon(QStyle.SP_FileDialogDetailedView))
        edit.clicked.connect(lambda checked=False, s=section: self.edit_record(s))
        delete = QPushButton("حذف")
        delete.setIcon(QApplication.style().standardIcon(QStyle.SP_TrashIcon))
        delete.setObjectName("danger")
        delete.clicked.connect(lambda checked=False, s=section: self.delete_record(s))
        actions.addWidget(search, 1)
        actions.addWidget(add)
        actions.addWidget(edit)
        actions.addWidget(delete)
        lay.addLayout(actions)
        table = QTableWidget(0, len(cfg["columns"]) + 1)
        table.setHorizontalHeaderLabels([""] + [c[1] for c in cfg["columns"]])
        self.prepare_table(table)
        table.setColumnHidden(0, True)
        table.doubleClicked.connect(lambda index, s=section: self.open_client_profile() if s == "الموكلون" else self.edit_record(s))
        if section == "الموكلون":
            table.cellClicked.connect(lambda row, col: self.open_client_profile() if col == 3 else None)
        lay.addWidget(table, 1)
        self.tables[section] = {"table": table, "search": search}
        return panel

    def toggle_sidebar(self):
        self.sidebar_expanded = not self.sidebar_expanded
        self.sidebar.setFixedWidth(252 if self.sidebar_expanded else 82)
        self.collapse_button.setText("طي القائمة  ◂" if self.sidebar_expanded else "توسيع القائمة  ▸")
        self.collapse_button.setMinimumHeight(38)
        self.collapse_button.setToolTip("اضغط لطي القائمة الجانبية" if self.sidebar_expanded else "اضغط لتوسيع القائمة الجانبية")
        for name, button in self.nav_buttons.items():
            button.setText(name if self.sidebar_expanded else "")
            button.setToolTip(name)
            button.setStyleSheet("QPushButton#nav{text-align:right;padding:13px 14px;}" if self.sidebar_expanded else "QPushButton#nav{text-align:center;padding:13px 4px;}")
        for label in (self.logo_label, self.brand_label, self.subtitle_label, self.footer_label):
            label.setVisible(self.sidebar_expanded)
        self.collapse_button.setToolTip("طي أو توسيع القائمة الجانبية (Ctrl+B)")

    def _workspace_tab_changed(self, index):
        if index < 0:
            return
        name = self.stack.tabText(index)
        if name not in self.pages:
            return
        self.current_section = name
        for section, button in self.nav_buttons.items():
            button.setProperty("selected", "true" if section == name else "false")
            button.style().unpolish(button)
            button.style().polish(button)
        if name in self.CONFIG:
            self.load_table(name)

    def navigate(self, name):
        self.current_section = name
        target = self.pages[name]
        self.stack.setCurrentWidget(target)
        effect = QGraphicsOpacityEffect(target)
        target.setGraphicsEffect(effect)
        effect.setOpacity(0.72)
        self._page_animation = QPropertyAnimation(effect, b"opacity", self)
        self._page_animation.setDuration(190)
        self._page_animation.setStartValue(0.72)
        self._page_animation.setEndValue(1.0)
        self._page_animation.setEasingCurve(QEasingCurve.OutCubic)
        self._page_animation.start()
        for section, button in self.nav_buttons.items():
            button.setProperty("selected", "true" if section == name else "false")
            button.style().unpolish(button)
            button.style().polish(button)
        if name in self.CONFIG:
            self.load_table(name)

    def query_for_section(self, section, term=""):
        cfg = self.CONFIG[section]
        table = cfg["table"]
        joins = ""
        if table == "cases":
            joins = " LEFT JOIN clients ON clients.id=cases.client_id "
            select = "cases.*, clients.full_name AS client_name"
        elif table == "powers":
            joins = " LEFT JOIN clients ON clients.id=powers.client_id "
            select = "powers.*, clients.full_name AS client_name"
        elif table == "documents":
            joins = " LEFT JOIN clients ON clients.id=documents.client_id LEFT JOIN cases ON cases.id=documents.case_id "
            select = "documents.*, clients.full_name AS client_name, CASE WHEN cases.id IS NULL THEN '' ELSE cases.case_number || ' / ' || cases.case_year END AS case_label"
        elif table == "sessions":
            joins = " LEFT JOIN clients ON clients.id=sessions.client_id LEFT JOIN cases ON cases.id=sessions.case_id "
            select = "sessions.*, clients.full_name AS client_name, CASE WHEN cases.id IS NULL THEN '' ELSE cases.case_number || ' / ' || cases.case_year END AS case_label"
        elif table == "finance":
            joins = " LEFT JOIN clients ON clients.id=finance.client_id "
            select = "finance.*, clients.full_name AS client_name"
        elif table == "clients":
            select = "clients.*, (SELECT cases.case_number || CASE WHEN COALESCE(cases.case_year, '')='' THEN '' ELSE ' / ' || cases.case_year END FROM cases WHERE cases.client_id=clients.id ORDER BY CAST(cases.case_number AS INTEGER), cases.case_year LIMIT 1) AS first_case"
        else:
            select = "*"
        sql = "SELECT " + select + " FROM " + table + joins
        args = []
        if term:
            fields = cfg["search"]
            clauses = []
            for field in fields:
                clauses.append("CAST(" + table + "." + field + " AS TEXT) LIKE ?")
                args.append("%" + term + "%")
            if table != "clients":
                clauses.append("clients.full_name LIKE ?")
                args.append("%" + term + "%")
            sql += " WHERE " + " OR ".join(clauses)
        if table == "clients":
            sql += " ORDER BY CASE WHEN first_case IS NULL OR first_case='' THEN 1 ELSE 0 END, CAST((SELECT cases.case_number FROM cases WHERE cases.client_id=clients.id ORDER BY CAST(cases.case_number AS INTEGER), cases.case_year LIMIT 1) AS INTEGER), full_name COLLATE NOCASE"
        else:
            sql += " ORDER BY " + table + ".id DESC"
        con = connect()
        result = con.execute(sql, args).fetchall()
        con.close()
        return result

    def load_table(self, section):
        if section not in self.tables:
            return
        info = self.tables[section]
        term = info["search"].text().strip()
        data = self.query_for_section(section, term)
        cfg = self.CONFIG[section]
        table = info["table"]
        table.setSortingEnabled(False)
        table.setRowCount(len(data))
        for r, record in enumerate(data):
            table.setItem(r, 0, QTableWidgetItem(str(record["id"])))
            for c, (field, label) in enumerate(cfg["columns"], start=1):
                value = record[field] if field in record.keys() else ""
                if field == "amount" and value not in (None, ""):
                    try:
                        value = "{:,.2f} ج.م".format(float(value))
                    except (TypeError, ValueError):
                        value = str(value)
                elif field in ("entry_date", "session_date", "next_session", "issue_date") and value:
                    try:
                        from datetime import datetime
                        parsed = datetime.strptime(str(value)[:10], "%Y-%m-%d")
                        value = parsed.strftime("%d/%m/%Y")
                    except ValueError:
                        value = str(value)
                item = QTableWidgetItem(str(value or ""))
                table.setItem(r, c, item)
        table.setSortingEnabled(True)

    def fields_for(self, section):
        clients = client_choices()
        cases = case_choices()
        if section == "القضايا":
            return [
                ("case_number", "رقم القضية *", "text", []),
                ("case_year", "السنة", "text", []),
                ("case_type", "نوع القضية", "text", []),
                ("court", "المحكمة", "text", []),
                ("circuit", "الدائرة", "text", []),
                ("client_id", "الموكل", "combo", clients),
                ("status", "حالة القضية", "combo", [(x, x) for x in ["منظورة", "مؤجلة", "محجوزة للحكم", "منتهية"]]),
                ("next_session", "موعد الجلسة القادمة", "date", []),
                ("notes", "ملاحظات", "memo", [])
            ]
        if section == "التوكيلات":
            return [
                ("power_number", "رقم التوكيل", "text", []),
                ("power_type", "نوع التوكيل", "text", []),
                ("issue_date", "تاريخ التوكيل", "date", []),
                ("office", "مكتب التوثيق", "text", []),
                ("client_id", "الموكل", "combo", clients),
                ("notes", "ملاحظات", "memo", [])
            ]
        if section == "المستندات":
            return [
                ("title", "اسم المستند *", "text", []),
                ("category", "تصنيف المستند", "combo", [(x, x) for x in ["توكيل", "عقد", "حكم", "مذكرة", "إيصال", "أخرى"]]),
                ("client_id", "الموكل", "combo", clients),
                ("case_id", "القضية المرتبطة", "combo", cases),
                ("file_path", "مسار الملف", "text", []),
                ("notes", "ملاحظات", "memo", [])
            ]
        if section == "الجلسات":
            return [
                ("session_date", "تاريخ الجلسة", "date", []),
                ("session_time", "وقت الجلسة", "text", []),
                ("court", "المحكمة", "text", []),
                ("client_id", "الموكل", "combo", clients),
                ("case_id", "القضية", "combo", cases),
                ("details", "تفاصيل الجلسة", "memo", []),
                ("result", "ما تم في الجلسة", "memo", [])
            ]
        if section == "الحسابات":
            return [
                ("entry_date", "تاريخ الحركة", "date", []),
                ("entry_type", "نوع الحركة", "combo", [("أتعاب", "أتعاب"), ("دفعة", "دفعة"), ("مصروف", "مصروف"), ("رد مبلغ", "رد مبلغ")]),
                ("description", "البيان", "text", []),
                ("amount", "المبلغ", "text", []),
                ("client_id", "الموكل", "combo", clients),
                ("case_id", "القضية", "combo", cases),
                ("notes", "ملاحظات", "memo", [])
            ]
        return []

    def add_record(self, section):
        if section == "الموكلون":
            dialog = ClientDialog(self)
            if dialog.exec() != QDialog.Accepted:
                return
            name = dialog.name.text().strip()
            if not name:
                QMessageBox.warning(self, "بيانات ناقصة", "اكتب اسم الموكل أولاً.")
                return
            con = connect()
            cur = con.execute(
                "INSERT INTO clients(full_name, phone, national_id, address, notes) VALUES(?,?,?,?,?)",
                (name, dialog.phone.text().strip(), dialog.nid.text().strip(),
                 dialog.address.text().strip(), dialog.notes.toPlainText().strip())
            )
            con.execute("UPDATE clients SET file_number=? WHERE id=?", ("م-" + str(cur.lastrowid).zfill(5), cur.lastrowid))
            con.commit()
            con.close()
            self.refresh_all()
            self.navigate("الموكلون")
            return
        fields = self.fields_for(section)
        dialog = RecordDialog(self, "إضافة " + section[:-1] if section.endswith("ت") else "إضافة سجل في " + section, fields)
        if dialog.exec() != QDialog.Accepted:
            return
        values = dialog.values()
        if section == "القضايا" and not values.get("case_number"):
            QMessageBox.warning(self, "بيانات ناقصة", "رقم القضية مطلوب.")
            return
        if section == "المستندات" and not values.get("title"):
            QMessageBox.warning(self, "بيانات ناقصة", "اسم المستند مطلوب.")
            return
        if section == "المستندات" and values.get("file_path"):
            values["file_path"] = self.copy_document(values["file_path"])
        if self.save_entity(section, values):
            self.refresh_all()

    def save_entity(self, section, values, record_id=None):
        table = self.CONFIG[section]["table"]
        allowed = [f[0] for f in self.fields_for(section)]
        values = {k: v for k, v in values.items() if k in allowed}
        if "amount" in values:
            try:
                values["amount"] = float(str(values["amount"] or 0).replace(",", "."))
                if values["amount"] < 0:
                    raise ValueError
            except ValueError:
                QMessageBox.warning(self, "قيمة غير صحيحة", "اكتب مبلغاً صحيحاً موجباً أو صفراً.")
                return False
        con = None
        try:
            con = connect()
            if record_id:
                assignments = ", ".join([k + " = ?" for k in values])
                con.execute("UPDATE " + table + " SET " + assignments + " WHERE id=?", list(values.values()) + [record_id])
            else:
                keys = list(values.keys())
                placeholders = ",".join(["?"] * len(keys))
                con.execute("INSERT INTO " + table + "(" + ",".join(keys) + ") VALUES(" + placeholders + ")", [values[k] for k in keys])
            con.commit()
            return True
        except sqlite3.Error as exc:
            if con:
                con.rollback()
            QMessageBox.critical(self, "تعذر حفظ البيانات", "لم يتم حفظ السجل.\nتفاصيل الخطأ: " + str(exc))
            return False
        finally:
            if con:
                con.close()

    def start_voice_command(self):
        if getattr(self, "_voice_command_worker", None) is not None and self._voice_command_worker.isRunning():
            return
        if not self.settings.value("voice/online_consent", False, type=bool):
            answer = QMessageBox.question(
                self, "المساعد الصوتي العربي",
                "سيتم إرسال التسجيل الصوتي عبر الإنترنت إلى Google لتحويله إلى نص. لا يحفظ البرنامج التسجيل. هل توافق على استخدام هذه الخدمة؟",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if answer != QMessageBox.Yes:
                return
            self.settings.setValue("voice/online_consent", True)
        self.global_voice_button.setText("🎙 استمع إليك الآن...")
        worker = ArabicSpeechWorker(self)
        self._voice_command_worker = worker
        worker.recognized.connect(self.handle_voice_command_result)
        worker.failed.connect(self.handle_voice_command_error)
        worker.finished.connect(lambda: self.global_voice_button.setText("🎙 المساعد الصوتي"))
        worker.start()

    def handle_voice_command_error(self, message):
        QMessageBox.warning(self, "المساعد الصوتي", message)

    def handle_voice_command_result(self, text):
        if text.startswith("جارٍ الاستماع"):
            return
        command = text.strip()
        normalized = command.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
        sections = {
            "الموكلون": ("الموكلون", "موكلين", "العملاء"),
            "القضايا": ("القضايا", "قضية", "القضيه"),
            "الجلسات": ("الجلسات", "جلسات", "جلسة", "جلسه"),
            "المستندات": ("المستندات", "المستندات", "الملفات"),
            "التوكيلات": ("التوكيلات", "توكيل"),
            "الحسابات": ("الحسابات", "الحساب", "المدفوعات")
        }
        if "جلسات اليوم" in normalized or "جلسات النهارده" in normalized:
            self.navigate("الجلسات")
            QMessageBox.information(self, "المساعد الصوتي", "تم فتح قسم الجلسات. استخدم البحث أو الفرز لعرض جلسات اليوم.")
            return
        if "افتح" in normalized or "اعرض" in normalized or "اذهب" in normalized or "روح" in normalized:
            for section, words in sections.items():
                if any(word in normalized for word in words):
                    self.navigate(section)
                    if section == "الموكلون":
                        name = normalized
                        for token in ("افتح", "اعرض", "ملف", "الموكل", "الموكلين", "اذهب", "الى", "روح"):
                            name = name.replace(token, " ")
                        name = " ".join(name.split())
                        if len(name) >= 3:
                            con = connect()
                            match = con.execute("SELECT id,full_name FROM clients WHERE full_name LIKE ? ORDER BY id DESC LIMIT 2", ("%" + name + "%",)).fetchall()
                            con.close()
                            if len(match) == 1:
                                ClientProfileDialog(self, int(match[0]["id"])).exec()
                            elif len(match) > 1:
                                QMessageBox.information(self, "نتائج متشابهة", "وجدت أكثر من موكل بهذا الاسم. استخدم البحث لتحديد المقصود.")
                            else:
                                QMessageBox.information(self, "المساعد الصوتي", "لم أجد موكلاً بهذا الاسم. تم فتح قسم الموكلين.")
                    return
        QMessageBox.information(self, "المساعد الصوتي", "سمعت: «{}»\nلم أتعرف على أمر مدعوم. جرّب: افتح الموكلين، افتح القضايا، اعرض جلسات اليوم.".format(command))

    def open_client_profile(self):
        if "الموكلون" not in self.tables:
            return
        table = self.tables["الموكلون"]["table"]
        row = table.currentRow()
        if row < 0:
            return
        item = table.item(row, 0)
        if not item:
            return
        ClientProfileDialog(self, int(item.text())).exec()

    def selected_id(self, section):
        table = self.tables[section]["table"]
        row = table.currentRow()
        if row < 0:
            QMessageBox.information(self, "اختر سجلًا", "حدد السجل الذي تريد التعامل معه أولاً.")
            return None
        item = table.item(row, 0)
        return int(item.text()) if item else None

    def edit_record(self, section):
        record_id = self.selected_id(section)
        if record_id is None:
            return
        if section == "الموكلون":
            con = connect()
            record = con.execute("SELECT * FROM clients WHERE id=?", (record_id,)).fetchone()
            con.close()
            dialog = ClientDialog(self, record)
            if dialog.exec() == QDialog.Accepted:
                name = dialog.name.text().strip()
                if not name:
                    QMessageBox.warning(self, "بيانات ناقصة", "اكتب اسم الموكل.")
                    return
                con = connect()
                con.execute("UPDATE clients SET full_name=?, phone=?, national_id=?, address=?, notes=? WHERE id=?",
                            (name, dialog.phone.text().strip(), dialog.nid.text().strip(),
                             dialog.address.text().strip(), dialog.notes.toPlainText().strip(), record_id))
                con.commit()
                con.close()
                self.refresh_all()
            return
        table = self.CONFIG[section]["table"]
        con = connect()
        record = con.execute("SELECT * FROM " + table + " WHERE id=?", (record_id,)).fetchone()
        con.close()
        dialog = RecordDialog(self, "تعديل بيانات " + section, self.fields_for(section), record)
        if dialog.exec() == QDialog.Accepted:
            if self.save_entity(section, dialog.values(), record_id):
                self.refresh_all()

    def delete_record(self, section):
        record_id = self.selected_id(section)
        if record_id is None:
            return
        answer = QMessageBox.question(self, "تأكيد الحذف", "هل تريد حذف السجل المحدد؟")
        if answer != QMessageBox.Yes:
            return
        table = self.CONFIG[section]["table"]
        con = connect()
        con.execute("DELETE FROM " + table + " WHERE id=?", (record_id,))
        con.commit()
        con.close()
        self.refresh_all()

    def copy_document(self, source):
        path = Path(source)
        if not path.exists() or not path.is_file():
            return source
        target = FILES_DIR / path.name
        if target.exists():
            target = FILES_DIR / (path.stem + "_" + str(int(__import__("time").time())) + path.suffix)
        shutil.copy2(str(path), str(target))
        return str(target)

    def notification_items(self):
        today = QDate.currentDate().toString("yyyy-MM-dd")
        end_date = QDate.currentDate().addDays(7).toString("yyyy-MM-dd")
        con = connect()
        sessions = con.execute("""
            SELECT sessions.session_date, sessions.session_time, sessions.court,
                   sessions.details, clients.full_name AS client_name,
                   cases.case_number, cases.case_year
            FROM sessions
            LEFT JOIN clients ON clients.id=sessions.client_id
            LEFT JOIN cases ON cases.id=sessions.case_id
            WHERE sessions.session_date BETWEEN ? AND ?
            ORDER BY sessions.session_date, sessions.session_time
        """, (today, end_date)).fetchall()
        con.close()
        items=[]
        for r in sessions:
            case_label = (str(r["case_number"] or "") + " / " + str(r["case_year"] or "")).strip(" /")
            items.append("جلسة بتاريخ {} {} — {} — الموكل: {} — القضية: {}".format(
                r["session_date"], r["session_time"] or "", r["court"] or "المحكمة غير محددة",
                r["client_name"] or "غير محدد", case_label or "غير محددة"))
        return items

    def show_notifications(self):
        items = self.notification_items()
        if not items:
            QMessageBox.information(self, "التنبيهات", "لا توجد جلسات مسجلة خلال الأيام السبعة القادمة.")
            return
        QMessageBox.information(self, "التنبيهات والمواعيد القادمة", "\n\n".join("• " + x for x in items))

    def refresh_dashboard(self):
        con = connect()
        counts = {
            "clients": con.execute("SELECT COUNT(*) FROM clients").fetchone()[0],
            "cases": con.execute("SELECT COUNT(*) FROM cases").fetchone()[0],
            "powers": con.execute("SELECT COUNT(*) FROM powers").fetchone()[0],
            "sessions": con.execute("SELECT COUNT(*) FROM sessions WHERE session_date=?", (QDate.currentDate().toString("yyyy-MM-dd"),)).fetchone()[0]
        }
        recent = con.execute("SELECT file_number, full_name, phone, (SELECT case_number || CASE WHEN COALESCE(case_year, '')='' THEN '' ELSE ' / ' || case_year END FROM cases WHERE client_id=clients.id ORDER BY CAST(case_number AS INTEGER), case_year LIMIT 1) AS case_number FROM clients ORDER BY CASE WHEN case_number IS NULL THEN 1 ELSE 0 END, CAST(case_number AS INTEGER), full_name COLLATE NOCASE LIMIT 8").fetchall()
        con.close()
        if hasattr(self, "notification_button"):
            upcoming = len(self.notification_items())
            self.notification_button.setText("التنبيهات  •  {}".format(upcoming))
            self.notification_button.setToolTip("ELWAHA Legal: {} جلسة خلال الأيام السبعة القادمة".format(upcoming))
        for card, value in [
            (self.metric_clients, counts["clients"]), (self.metric_cases, counts["cases"]),
            (self.metric_sessions, counts["sessions"]), (self.metric_powers, counts["powers"])
        ]:
            card.value_label.setText(str(value))
        self.recent_table.setRowCount(len(recent))
        for r, record in enumerate(recent):
            for c, field in enumerate(["file_number", "case_number", "full_name", "phone"]):
                self.recent_table.setItem(r, c, QTableWidgetItem(str(record[field] or "")))

    def refresh_all(self):
        for section in self.tables:
            self.load_table(section)
        self.refresh_dashboard()

def main():
    initialize_db()
    # Stable Windows taskbar identity; the packaged EXE also receives the same ICO.
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("ELWAHA.Technology.LegalOffice.1")
        except Exception:
            pass
    app = QApplication(sys.argv)
    app.setApplicationName(PRODUCT_NAME)
    app.setOrganizationName(PUBLISHER_NAME)
    app.setWindowIcon(QIcon(asset_path("elwaha_legal.ico")))
    app.setLayoutDirection(Qt.RightToLeft)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
