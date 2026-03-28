from setuptools import find_packages, setup


setup(
    name="orphan-index",
    version="0.1.0",
    description="Index likely orphan files in a local tree.",
    package_dir={"": "src"},
    packages=find_packages(where="src"),
    include_package_data=True,
)
