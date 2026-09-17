from setuptools import find_packages, setup

setup(
    name="ai-usage",
    version="0.5.0",
    description="Desktop tray app for tracking Claude, Codex, and GitHub Copilot usage limits",
    author="jakubgrzywaczewski",
    url="https://github.com/jakubgrzywaczewski/ai-usage-gnome",
    license="MIT",
    packages=find_packages(exclude=["tests", "tests.*"]),
    package_data={"ai_usage": ["resources/*.svg"]},
    install_requires=[
        "requests>=2.28.0",
        "platformdirs>=4.0.0",
        'PyGObject>=3.42.0; sys_platform == "linux"',
        'pycairo>=1.20.0; sys_platform == "linux"',
        'secretstorage>=3.3.0; sys_platform == "linux"',
        'PySide6>=6.8.0; sys_platform == "win32"',
        'keyring>=25.0.0; sys_platform == "win32"',
    ],
    extras_require={
        "dev": ["pytest>=7", "ruff>=0.5"],
        "build": ['pyinstaller>=6.0; sys_platform == "win32"'],
    },
    entry_points={
        "console_scripts": [
            "ai-usage=ai_usage.main:main",
        ],
    },
    python_requires=">=3.10",
    classifiers=[
        "License :: OSI Approved :: MIT License",
        "Operating System :: POSIX :: Linux",
        "Operating System :: Microsoft :: Windows :: Windows 10",
        "Operating System :: Microsoft :: Windows :: Windows 11",
        "Environment :: X11 Applications :: GTK",
        "Programming Language :: Python :: 3",
        "Topic :: Utilities",
    ],
)
