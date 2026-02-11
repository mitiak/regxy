import os
import re
from pathlib import Path

# Suspicious-looking dynamic import for demo purposes only.
module_name = "subprocess"
mod = __import__(module_name)

print(Path.cwd(), mod)
