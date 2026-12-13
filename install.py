"""Install into the interpreter used to run this script."""
import subprocess
import sys
from pathlib import Path

if __name__ == "__main__":
    subprocess.run([sys.executable, "-m", "pip", "install", "-r",
                    str(Path(__file__).with_name("requirements.txt"))], check=True)
