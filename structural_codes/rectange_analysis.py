from shapely import Polygon

from structuralcodes import set_design_code
from structuralcodes.geometry import SurfaceGeometry, add_reinforcement
from structuralcodes.materials.concrete import create_concrete
from structuralcodes.materials.reinforcement import create_reinforcement
from structuralcodes.sections import BeamSection, BeamSectionCalculator

from matplotlib import pyplot as plt
import seaborn as sns

set_design_code("ec2_2004")

# Create concrete and reinforcement materials
fck = 45
fyk = 500
ftk = 550
Es = 200000
epsuk = 0.07

# These factory functions create concrete and reinforcement materials according
# to the globally set design code
concrete = create_concrete(fck=fck)
reinforcement = create_reinforcement(fyk=fyk, Es=Es, ftk=ftk, epsuk=epsuk)

# Define the geometry of the beam section
width = 1000
height = 600
polygon = Polygon([
    (-width / 2, -height / 2), 
    (width / 2, -height / 2), 
    (width / 2, height / 2), 
    (-width / 2, height / 2)
    ])

geometry = SurfaceGeometry(poly=polygon, material=concrete)

# Add reinforcement
diameter_reinf = 25
cover = 75

geometry = add_reinforcement(
    geometry,
    (
        -width / 2 + cover + diameter_reinf / 2,
        -height / 2 + cover + diameter_reinf / 2,
    ),
    diameter_reinf,
    reinforcement,
)  # The add_reinforcement function returns a CompoundGeometry
geometry = add_reinforcement(
    geometry,
    (
        width / 2 - cover - diameter_reinf / 2,
        -height / 2 + cover + diameter_reinf / 2,
    ),
    diameter_reinf,
    reinforcement,
)

# Create the beam section
section = BeamSection(geometry)


# Call the moment-curvature analysis method
moment_curvature = section.section_calculator.calculate_moment_curvature()

# Print the moment_curvature values
print('Curvature (1/m):', -moment_curvature.chi_y)
print('Moment (kNm):', -moment_curvature.m_y * 1e-6)

# Visualize moment-curvature relation with seaborn
sns.set_theme(style='whitegrid')
fig, ax = plt.subplots()
sns.lineplot(
    x=-moment_curvature.chi_y * 1e3,
    y=-moment_curvature.m_y * 1e-6,
    ax=ax,
    color='black',
)
ax.set_xlabel(r'$\chi_{\mathrm{y}}$ [1/m]')
ax.set_ylabel(r'$M_{\mathrm{y}}$ [kNm]')
ax.set_xlim(xmin=0)
ax.set_ylim(ymin=0)
plt.tight_layout()
plt.show()