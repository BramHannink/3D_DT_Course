# Exercises – Answer Sheet

**Student name:** Bram Hannink  
**Date:** 16 December 2026  
**Study case:** Predictive Neighbourhood Digital Twin for Solar Energy Potential and Electricity Demand – Noetsele, Nijverdal

## Chosen track

Track A – no programming: the 5 initial exercises

<!-- Review the proposed challenge-and-solution reflections against your actual experience before submission. Replace the image paths if your result files have different names or extensions. -->

## Track A – no programming

### Exercise A1: Visualizing Existing Data

[Tutorial](https://gip.itc.utwente.nl/education/exercises/guides/visualizing_existing_data/)

**Result**

![Exercise A1 – 3D terrain and building data](figures/track-a/Opdracht1_3D_Bag_Buildings.png)

![Exercise A1 – 3D terrain and building data](figures/track-a/Opdracht1_Terrein_Model.png)

**Reflection**

**What did you do?**

During this exercise, I used TerreSculptor to convert AHN elevation data into a 3D terrain model. Additionally, I used Blender to import and process existing 3DBAG building data of Enschede. The resulting 3D building model was exported as a Wavefront OBJ file, allowing it to be reused in other 3D modelling and visualisation applications.

**What did you struggle with, and how did you solve it?**

One of the main challenges was understanding the different data formats and how they could be exchanged between software applications. Working with geographical datasets requires attention to coordinate systems, scale and positioning. Following the tutorial step by step helped me understand the workflow and the purpose of the different software tools.

**How useful is it for your own digital twin? Will you use it in your final?**

This exercise is highly relevant to my Digital Twin of Noetsele, as it demonstrates how existing geographical datasets can be used to create a 3D representation of a neighbourhood without manually modelling every building. In particular, 3DBAG will be an important data source for analysing rooftop photovoltaic potential. AHN data could also support the representation of terrain and surrounding objects. Although the OBJ format is useful for visualisation, I intend to retain the original building geometry and attributes for the analytical functionalities of my Digital Twin.

---

### Exercise A2: QGIS to Blender

[Tutorial](https://gip.itc.utwente.nl/education/exercises/guides/qgis_to_blender/)

**Result**

![Exercise A2 – Building footprint and background map](figures/track-a/Opdracht2_Bovenaanzicht_Building.png)

**Reflection**

**What did you do?**

During this exercise, I used QGIS to digitise the footprint of a new building. I exported the building footprint as a shapefile and imported it into Blender, where it could serve as the basis for further 3D modelling. Additionally, I imported a background map into Blender to provide geographical context and improve the spatial visualisation of the building.

**What did you struggle with, and how did you solve it?**

The main challenge was using the mesh -> knife project tool as I first didn't really understand what it did and how it worked. I solved this by searching online tutorials and examples.

**How useful is it for your own digital twin? Will you use it in your final?**

This exercise is relevant to my Digital Twin of Noetsele because it demonstrates how GIS and 3D modelling software can complement each other. I intend to use QGIS to prepare geographical datasets, define the area of interest and select relevant buildings. Blender could be used to modify or visualise specific parts of the neighbourhood. However, manually digitising individual building footprints will not be necessary for most buildings, as these are already available through BAG and 3DBAG.

---

### Exercise A3: Creating a 3D Building in Blender

[Tutorial](https://gip.itc.utwente.nl/education/exercises/guides/creating_a_3d_building_in_blender/)

**Result**

![Exercise A3 – Modelled building in Blender](figures/track-a/Opdracht3_3D_Gebouw.png)

**Reflection**

**What did you do?**

During this exercise, I used Blender to create a detailed 3D model of the building based on the footprint obtained in the previous exercise. I added different shapes, heights and materials to represent the architectural characteristics of the building and improve its visual appearance. The completed model was exported as an FBX file, allowing it to be reused in other 3D visualisation applications.

**What did you struggle with, and how did you solve it?**

The main challenge was becoming familiar with the different modelling tools and functionalities in Blender. creating the desired building geometry and correctly applying materialse . By experimenting with different modelling techniques and following the tutorial, I gradually became more comfortable with the software.

**How useful is it for your own digital twin? Will you use it in your final?**

This exercise provided useful insights into creating and modifying detailed 3D building models. However, manually modelling every building in Noetsele would be too time-consuming and is unnecessary for the intended energy analysis. Therefore, I will primarily rely on existing 3DBAG LoD 2.2 models. Blender may still be useful for correcting geometries, adding specific objects or improving the visual representation of the neighbourhood. This exercise also helped me understand the importance of selecting a level of detail that matches the purpose of the Digital Twin.

---

### Exercise A4: OSM to 3D Model

[Tutorial](https://gip.itc.utwente.nl/education/exercises/guides/osm_to_3d_model/)

**Result**

![Exercise A4 – OSM road network](figures/track-a/Opdracht4_WegenNetwerk.png)

**Reflection**

**What did you do?**

During this exercise, I imported OpenStreetMap (OSM) data into QGIS to create a spatial representation of the road network. Based on the road classifications available in the OSM data, I applied different buffer widths to represent the dimensions of different road categories. The resulting road network was exported as a shapefile and imported into Blender. Finally, the model was exported as an FBX file for use in other 3D visualisation applications.

**What did you struggle with, and how did you solve it?**

The main challenge was understanding how attribute information could be used to assign different buffer widths to individual road categories. By following the tutorial and exploring the attribute table in QGIS, I gained a better understanding of how geographical data can be processed and transformed into meaningful spatial representations. This also demonstrated how existing datasets can be enriched before being imported into a 3D modelling environment.

**How useful is it for your own digital twin? Will you use it in your final?**

Although road infrastructure is not directly relevant to the energy calculations of my Digital Twin of Noetsele, it could improve the geographical context and recognisability of the neighbourhood. More importantly, this exercise demonstrated how spatial attributes can be used to automate geometric processing. A similar approach could be applied when classifying residential buildings or determining rooftop suitability for photovoltaic installations. I therefore expect to use similar GIS processing techniques, although detailed road modelling will not be a priority in my final Digital Twin.

---

### Exercise A5: Twinmotion

[Tutorial](https://gip.itc.utwente.nl/education/exercises/guides/twinmotion/)

**Result**

[Watch the Twinmotion visualisation video on YouTube](https://youtu.be/n6gHTMFlHEc)


**Reflection**

**What did you do?**

During this exercise, I brought the models and objects created in the previous exercises together in Twinmotion. This included the terrain model, existing buildings, the newly modelled building and the road network. I enhanced the terrain and surrounding environment to create a coherent and visually appealing scene. Finally, I created a video to present the integrated result and demonstrate how the individual models contributed to the complete 3D environment.

**What did you struggle with, and how did you solve it?**

A challenge in combining models from different applications is ensuring that their scale, position and visual appearance remain consistent. Reviewing the imported objects in the context of the complete scene and adjusting their representation can help identify issues that are less apparent when working with individual models. The exercise also highlights the importance of finding a balance between visual detail and the time and effort needed to create it.

**How useful is it for your own digital twin? Will you use it in your final?**

This exercise is useful for understanding how different spatial datasets and models can be integrated into a single visualisation and communicated to stakeholders. A recognisable representation of Noetsele could help municipal decision-makers interpret the spatial distribution of solar potential. However, a visually realistic environment alone does not provide predictive or analytical functionality. For my final Digital Twin, I intend to prioritise an interactive 3D interface linked to calculated solar potential, energy forecasts and scenario results. Twinmotion could be used to create supplementary visual material or a presentation video, rather than as the main analytical platform.
