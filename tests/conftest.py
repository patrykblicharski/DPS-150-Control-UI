import os
import sys

# make the project root importable (dps150, ui, tools) and keep Qt headless
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
