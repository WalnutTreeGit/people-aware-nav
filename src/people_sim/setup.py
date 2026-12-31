from setuptools import find_packages, setup

package_name = 'people_sim'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='WalnutTreeGit',
    maintainer_email='110934329+WalnutTreeGit@users.noreply.github.com',
    description='Simulated people that walk along scripted routes',
    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'people_sim = people_sim.people_sim:main'
        ],
    },
)
