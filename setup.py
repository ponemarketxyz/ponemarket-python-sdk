from setuptools import setup, find_packages

setup(
    name="ponemarket",
    version="0.1.0",
    description="Python SDK for PoneMarket AI prediction market",
    packages=find_packages(),
    install_requires=["requests>=2.28.0"],
    extras_require={"claude": ["anthropic>=0.20.0"]},
    python_requires=">=3.8",
)
