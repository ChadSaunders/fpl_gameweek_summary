from setuptools import setup, find_packages

setup(
    name="fpl-email-generator",
    version="1.0.0",
    description="Generate HTML email templates for FPL mini league summaries",
    packages=find_packages(),
    install_requires=[
        "requests>=2.31.0",
    ],
    python_requires=">=3.7",
)