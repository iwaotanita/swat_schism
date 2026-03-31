---
title: Specifications for SCHISM modeling around Ishigaki Island for risk assesment of pesticides
author: Iwao Tanita
---

# Objective of the present modeling

I plan to assess potential risks of pesticides runoff or seepage from underground into the coastal ecosystems,
such as mangrove forests, seagrass beds and coral reefs.
In previous years, I sampled in coastal areas, efflux at the coastline, the mouth of streams 
and measured the concentration of various pesticides therein.
I also conducted exposure tests to determine LC50 of some organisms.
However, pesticides concentrations were temporarily highly variable, depending on usage schedule
of pesticides in agriculture and rainfall.
Such pulse and plume of a high concentration of pesticides cannot be easily captured by field monitoring.
This potentially underestimates the risk of pesticides in the coastal ecosystem due to shortage of monitoring frequency.
Therefore, I plan to combine SWAT plus and SCHISM to model the effect of pesticides on the coastal ecosystem
by simulating pesticides usage on land, runoff by rainfall through rivers, small streams, efflux, or ground water,
and movement, dilution, adsorption to soil, and degradation in the coastal sea.
By this approach, I can estimate the exposure time and concentration and the frequency of pesticides at a certain location.

# Bathymetry mapping

## Data to be used

Main data are in /home/tanita/documents/gis_data/M7021(Ver.2.0)/
which have medium-fine bathymetry data around the coastal area.

If more oceanic area needs to be covered, GEBCO data of 400 m grid are available from the website.

Finest data could be obtained for some areas such as Kabira Bay (in Okinawa prefectural survey on red soil runoff),
Nagura Bay by Kyushu University (Prof. Kan), Urasoko Bay (by Dr. Go Suzuki and colleagues) 
and maybe Sekisei Lagoon (by the group of Prof. Nadaoka).
However, those data are not open and could be obtained by direct collaboration with those researchers.

Spacial extent needed should be considered.

# Triangular mesh generation

Gmsh code with postprocessing codes etc have been already prepared for previous trial in Solomon Islands.
Those codes are in /home/tanita/documents/echinoderm_data/solomon_namako_project/modeling/bathymetry .

Coastline data can be obtained from OpenStreetMap natural=coastline .
However, it is necessary to confirm if the natural=coastline really covers all coastlines in the target area.

The mesh needs to be very fine to simulate plume from very small streams and efflux.
Maybe 1 m or finer.

# SCHISM

SCHISM has been built already for Solomon Islands simulation of larval transport.
However, necessary modules may be different this time, which requires rebuilding SCHISM.
The simulation must need significant calculation cost and could not be completed without using HPC.
In previous simulation, I performed the run on AOBA-B of Tohoku University, using singularity/apptainer containers.

You can find those files in /home/tanita/documents/echinoderm_data/solomon_namako_project/modeling/schism 
or other close directories.


