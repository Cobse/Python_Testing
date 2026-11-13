"""Quickstart example."""

from shapely import Polygon

from structuralcodes import set_design_code
from structuralcodes.geometry import SurfaceGeometry, add_reinforcement
from structuralcodes.materials.concrete import create_concrete
from structuralcodes.materials.reinforcement import create_reinforcement
from structuralcodes.sections import BeamSection

import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Polygon as MplPolygon
import numpy as np
import seaborn as sns


def plot_section_with_reinforcement(geometry, output_path):
    fig, ax = plt.subplots(figsize=(7, 4))

    for surface in geometry.geometries:
        exterior = np.asarray(surface.polygon.exterior.coords)
        ax.add_patch(
            MplPolygon(
                exterior,
                closed=True,
                facecolor='lightgray',
                edgecolor='black',
                linewidth=1.5,
                zorder=1,
            )
        )

        for interior in surface.polygon.interiors:
            hole = np.asarray(interior.coords)
            ax.add_patch(
                MplPolygon(
                    hole,
                    closed=True,
                    facecolor='white',
                    edgecolor='black',
                    linewidth=1.0,
                    zorder=2,
                )
            )

    for bar in geometry.point_geometries:
        ax.add_patch(
            Circle(
                (bar.x, bar.y),
                bar.diameter / 2,
                facecolor='tab:blue',
                edgecolor='black',
                linewidth=1.0,
                zorder=3,
            )
        )

    ax.set_aspect('equal', adjustable='box')
    ax.set_xlabel('y [mm]')
    ax.set_ylabel('z [mm]')
    ax.set_title('Section with reinforcement')
    ax.grid(True, color='0.9')
    ax.autoscale_view()
    ax.margins(0.08)
    fig.tight_layout()
    fig.savefig(output_path, dpi=300)
    return fig, ax

# Set the active design code
set_design_code('ec2_2004')

# Create a concrete and a reinforcement
fck = 45
fyk = 500
ftk = 550
Es = 200000
epsuk = 0.07

# These factory functions create concrete and reinforcement materials according
# to the globally set design code
concrete = create_concrete(fck=fck)
reinforcement = create_reinforcement(fyk=fyk, Es=Es, ftk=ftk, epsuk=epsuk)

# This second concrete material is only used for plotting comparison. It keeps
# the same fck, but changes the EC2 parabola-rectangle ultimate compression
# strain eps_cu2 from the default 3.5 per mille to 10 per mille. The structural
# section below still uses the original concrete material defined above.
concrete_eps_cu2_10 = create_concrete(fck=fck, eps_cu2=0.010)

# Plot the concrete and reinforcement stress-strain curves
# The material objects wrap a constitutive law object. The constitutive law is
# the object that actually knows how to convert strain -> stress.
concrete_law = concrete.constitutive_law
concrete_eps_cu2_10_law = concrete_eps_cu2_10.constitutive_law
reinforcement_law = reinforcement.constitutive_law

# structuralcodes uses the usual analysis convention: compression is negative
# and tension is positive. For the EC2-style plot below, we will flip the sign
# of concrete values so compression appears as positive on the axes.
eps_c_min, eps_c_max = concrete_law.get_ultimate_strain()
eps_c_10_min, eps_c_10_max = concrete_eps_cu2_10_law.get_ultimate_strain()
eps_s_min, eps_s_max = reinforcement_law.get_ultimate_strain()

# np.linspace(start, stop, number_of_points) creates evenly spaced values.
# Here it gives us many strain values where we want to evaluate stress. That
# lets us draw a smooth curve instead of manually calculating point by point.
# Concrete is sampled from ultimate compression strain to zero strain.
concrete_strains = np.linspace(eps_c_min, 0, 500)
# Same idea, but for the comparison concrete with eps_cu2 = 10 per mille.
concrete_eps_cu2_10_strains = np.linspace(eps_c_10_min, 0, 500)
# Reinforcement is sampled from zero tension strain to ultimate tension strain.
reinforcement_strains = np.linspace(0, eps_s_max, 500)

# Since reinforcement also may have negative strain values we want to show this is as well
# in the plot, we will sample some negative strains as well.
reinforcement_strains_negative = np.linspace(eps_s_min, 0, 500)


# fig is the whole figure window. axes is an array containing the two subplots.
# axes[0] is the concrete subplot, axes[1] is the reinforcement subplot.
fig, axes = plt.subplots(1, 2, figsize=(11, 4))

# concrete_law.get_stress(...) accepts the whole NumPy array and returns a NumPy
# array of stresses with the same length. This vectorized style is faster and
# cleaner than writing a Python for-loop for each strain value.
sns.lineplot(
    # Strain is dimensionless. Multiplying by 1e3 converts it to per mille.
    # The minus signs make the compression branch appear in positive EC2 form.
    x=-concrete_strains * 1e3,
    y=-concrete_law.get_stress(concrete_strains),
    ax=axes[0],
    color='tab:blue',
    label='EC2 default eps_cu2 = 3.5‰',
)
sns.lineplot(
    x=-concrete_eps_cu2_10_strains * 1e3,
    y=-concrete_eps_cu2_10_law.get_stress(concrete_eps_cu2_10_strains),
    ax=axes[0],
    color='tab:orange',
    linestyle='--',
    label='Comparison eps_cu2 = 10‰',
)
# axvline draws a vertical reference line. Here it marks ultimate compression
# strain for the concrete curve.
axes[0].axvline(-eps_c_min * 1e3, color='black', linestyle='--', linewidth=1)
axes[0].axvline(-eps_c_10_min * 1e3, color='tab:orange', linestyle='--', linewidth=1)
axes[0].set_title('Concrete, EC2 parabola-rectangle')
axes[0].set_xlabel(r'compression strain $-\varepsilon_c$ [‰]')
axes[0].set_ylabel(r'compression stress $-\sigma_c$ [MPa]')
axes[0].legend()
axes[0].grid(True)

sns.lineplot(
    x=reinforcement_strains * 1e3,
    y=reinforcement_law.get_stress(reinforcement_strains),
    ax=axes[1],
    color='tab:red',
)
sns.lineplot(
    x=reinforcement_strains_negative * 1e3,
    y=reinforcement_law.get_stress(reinforcement_strains_negative),
    ax=axes[1],
    color='tab:red',
    linestyle='--'
)
# Reinforcement reference lines: dashed for ultimate values, dotted for yield.
axes[1].axvline(eps_s_max * 1e3, color='black', linestyle='--', linewidth=1)
axes[1].axvline(reinforcement.epsyd * 1e3, color='black', linestyle=':', linewidth=1)
axes[1].axhline(reinforcement.fyd(), color='black', linestyle=':', linewidth=1)
axes[1].axhline(reinforcement.ftd(), color='black', linestyle='--', linewidth=1)
axes[1].set_title('Reinforcement, EC2 design')
axes[1].set_xlabel(r'tensile strain $\varepsilon_s$ [‰]')
axes[1].set_ylabel(r'tensile stress $\sigma_s$ [MPa]')
axes[1].grid(True)

# tight_layout adjusts subplot spacing so labels and titles do not overlap.
plt.tight_layout()
plt.show()

# Create a rectangular geometry
width = 1000
height = 500
polygon = Polygon(
    [
        (-width / 2, -height / 2),
        (width / 2, -height / 2),
        (width / 2, height / 2),
        (-width / 2, height / 2),
    ]
)  # We leverage shapely to create geometries
geometry = SurfaceGeometry(
    poly=polygon, material=concrete
)  # A SurfaceGeometry is a shapely Polygon with an assigned material

# Add reinforcement
diameter_reinf = 25
cover = 50

# Add geometry based on center distance of the reinforcement bars. 
# We want to take the width and height and distribute it evenly between the cover and the center of the bars. The add_reinforcement
# function returns a CompoundGeometry, which can contain both surface and point geometries. This allows us to keep track of the concrete and reinforcement in the same geometry object.

rebar_count = 5
rebar_spacing = (width - 2 * cover - diameter_reinf) / (rebar_count - 1)
for i in range(rebar_count):
    geometry = add_reinforcement(
        geometry,
        (
            -width / 2 + cover + diameter_reinf / 2 + i * rebar_spacing,
            -height / 2 + cover + diameter_reinf / 2,
        ),
        diameter_reinf,
        reinforcement,
    )

# Lets do the same for the top reinforcement layer, same count
for i in range(rebar_count):
    geometry = add_reinforcement(
        geometry,
        (
            -width / 2 + cover + diameter_reinf / 2 + i * rebar_spacing,
            height / 2 - cover - diameter_reinf / 2,
        ),
        diameter_reinf,
        reinforcement,
    )


fig_section, ax_section = plot_section_with_reinforcement(
    geometry,
    'section_with_reinforcement.png',
)
plt.show()

# Create section
section = BeamSection(geometry)

# Calculate the moment-curvature response
moment_curvature = section.section_calculator.calculate_moment_curvature()

# Print the moment_curvature values
print('Curvature (1/m):', -moment_curvature.chi_y)
print('Moment (kNm):', -moment_curvature.m_y * 1e-6)


# Visualize moment-curvature relation with seaborn
sns.set_theme(style='whitegrid')
fig, ax = plt.subplots()
sns.lineplot(
    # moment_curvature.chi_y is stored in 1/mm, so multiplying by 1e3 converts
    # it to 1/m. m_y is stored in Nmm, so multiplying by 1e-6 gives kNm.
    # The minus signs are used only to show this bending direction as positive.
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