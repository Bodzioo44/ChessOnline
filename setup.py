
import os
import sys
import subprocess
import venv

VENV_DIR = "venv"
REQUIREMENTS = "requirements.txt"
REQUIRED_VERSION = (3, 11)

# Check Python version
if sys.version_info[:2] != REQUIRED_VERSION:
    print(
        f"Error: Python 3.11 is required, "
        f"but Python {sys.version_info.major}.{sys.version_info.minor} is running."
    )
    sys.exit(1)

# Create virtual environment if it doesn't exist
if not os.path.exists(VENV_DIR):
    print("Creating Python 3.11 virtual environment...")
    venv.create(VENV_DIR, with_pip=True)

# Find the venv Python executable
if os.name == "nt":
    python = os.path.join(VENV_DIR, "Scripts", "python.exe")
else:
    python = os.path.join(VENV_DIR, "bin", "python")

# Verify the venv Python version
subprocess.check_call([
    python, "-c",
    "import sys; assert sys.version_info[:2] == (3, 11), 'Virtual environment must use Python 3.11'"
])

# Upgrade pip
subprocess.check_call([
    python, "-m", "pip", "install", "--upgrade", "pip"
])

# Install dependencies
if os.path.exists(REQUIREMENTS):
    subprocess.check_call([
        python, "-m", "pip", "install", "-r", REQUIREMENTS
    ])

print("\nSetup complete!")
print(f"Python: {python}")
print("Virtual environment:", VENV_DIR)
