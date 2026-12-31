from setuptools import find_packages, setup

package_name = 'people_nav_bringup'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/launch', ['launch/demo.launch.py']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='WalnutTreeGit',
    maintainer_email='110934329+WalnutTreeGit@users.noreply.github.com',
    description='Launch file that starts the whole people-aware navigation demo',
    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
)
