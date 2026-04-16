from setuptools import setup, Extension
import sysconfig
import pybind11


def get_extensions():
    python_include = sysconfig.get_path("include")
    python_libs = sysconfig.get_config_var("LIBDIR")
    python_version = sysconfig.get_config_var("VERSION")

    extension = Extension(
        "cpp_algorithms",
        include_dirs=[
            python_include,
            pybind11.get_include(),
            pybind11.get_include(True),
        ],
        language="c++",
        sources=["cpp_algorithms.cpp"],
        extra_compile_args=[
            "-O3",
            "-std=c++17",
            "-fPIC",
        ],
    )
    return [extension]


if __name__ == "__main__":
    setup(
        name="cpp_algorithms",
        version="0.1.0",
        description="High-performance C++ trading algorithms",
        ext_modules=get_extensions(),
        install_requires=[
            "pybind11>=2.6.0",
        ],
    )