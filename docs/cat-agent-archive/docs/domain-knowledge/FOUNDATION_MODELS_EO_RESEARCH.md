# Earth Observation Foundation Models for Wildfire Damage Assessment

## Deep Research Report

**Date**: 2026-03-26
**Purpose**: Comprehensive survey of every relevant foundation model, pre-trained model, and embedding approach that could be used for building-level wildfire damage prediction from remote sensing data.

---

## Table of Contents

1. [Executive Summary](#executive-summary)
2. [Foundation Models Catalog](#foundation-models-catalog)
   - [IBM-NASA Prithvi-EO-2.0](#1-ibm-nasa-prithvi-eo-20)
   - [Google DeepMind AlphaEarth Foundations](#2-google-deepmind-alphaearth-foundations)
   - [IBM-ESA TerraMind](#3-ibm-esa-terramind)
   - [Clay Foundation Model](#4-clay-foundation-model)
   - [SatCLIP](#5-satclip)
   - [TESSERA](#6-tessera)
   - [SatMAE](#7-satmae)
   - [Scale-MAE](#8-scale-mae)
   - [SSL4EO-S12 and SSL4EO-L](#9-ssl4eo-s12-and-ssl4eo-l)
   - [SpectralGPT](#10-spectralgpt)
   - [SatlasNet / SatlasPretrain](#11-satlasnet--satlaspretrain)
   - [MMEarth (MP-MAE)](#12-mmearth-mp-mae)
3. [Damage Assessment Models](#damage-assessment-models)
   - [xView2 Challenge Models](#13-xview2-challenge-models)
   - [SpaceNet Challenge Models](#14-spacenet-challenge-models)
   - [MambaBDA](#15-mambabda)
   - [DeepDamageNet](#16-deepdamagenet)
   - [RaVAEn](#17-ravaen)
   - [DamageCAT / DAHiTra](#18-damagecat--dahitra)
4. [Wildfire-Specific Models](#wildfire-specific-models)
   - [FlameViT](#19-flamevit)
   - [FireViTNet](#20-firevitnet)
   - [TS-SatFire Baselines](#21-ts-satfire-baselines)
   - [Prithvi-EO BurnScars](#22-prithvi-eo-burnscars)
5. [Vision Foundation Models Applied to EO](#vision-foundation-models-applied-to-eo)
   - [DINOv2 for Remote Sensing](#23-dinov2-for-remote-sensing)
   - [SAM / SAM2 for Disaster Assessment](#24-sam--sam2-for-disaster-assessment)
6. [Commercial / Operational Systems](#commercial--operational-systems)
   - [ICEYE Wildfire Insights](#25-iceye-wildfire-insights)
   - [ZestyAI Z-FIRE](#26-zestyai-z-fire)
   - [Cape Analytics Defensible Space](#27-cape-analytics-defensible-space)
   - [Esri ArcGIS Pretrained Models](#28-esri-arcgis-pretrained-models)
7. [Key Datasets and Benchmarks](#key-datasets-and-benchmarks)
8. [Critical Analysis: Pre-Fire Vulnerability vs Post-Fire Detection](#critical-analysis)
9. [Resolution Requirements for Building-Level Assessment](#resolution-requirements)
10. [Foundation Model Embeddings vs Hand-Crafted GIS Features](#embeddings-vs-handcrafted)
11. [Recommended Architecture for CAT Agent](#recommended-architecture)
12. [Sources](#sources)

---

## Executive Summary

This report catalogs 28+ models and systems relevant to building-level wildfire damage prediction. The field is converging on a clear architecture: **self-supervised foundation models** pre-trained on massive satellite archives produce general-purpose embeddings that can be fine-tuned or used as features for specific downstream tasks including wildfire damage assessment.

### Key Findings

1. **AlphaEarth Foundations** (Google DeepMind, 2025) is the most production-ready embedding system -- 64-dimensional vectors at 10m resolution, global annual coverage 2017-2024, available in Google Earth Engine. Already demonstrated for wildfire risk prediction.

2. **Prithvi-EO-2.0** (IBM/NASA, 2024) is the leading open-source geospatial FM with a fine-tuned burn scar model achieving 83.2% IoU. Available on Hugging Face with TerraTorch fine-tuning toolkit.

3. **TerraMind** (IBM/ESA, 2025) outperforms all other EO foundation models on the PANGAEA benchmark by 8%+, with unique any-to-any multimodal generation capability.

4. **For building-level damage assessment**, 0.3-1m resolution is required (VHR imagery from Maxar/WorldView, Capella SAR). Foundation models trained on 10-30m Sentinel/Landsat data cannot directly assess individual buildings but can provide contextual embeddings for surrounding landscape.

5. **Pre-fire vulnerability assessment IS possible** using satellite embeddings. ZestyAI's Z-FIRE model (94% accuracy on LA Palisades Fire prediction) and AlphaEarth wildfire risk workflows demonstrate that pre-fire landscape characteristics captured in embeddings correlate with building survival.

6. **A single foundation model embedding CAN replace 5-10 hand-crafted features** (slope, canopy, fuel load, NDVI, etc.) -- AlphaEarth's 64-dim embedding encodes terrain, vegetation, climate, and land use in a compact representation. CARTO workflows have validated this for wildfire risk scoring.

---

## Foundation Models Catalog

### 1. IBM-NASA Prithvi-EO-2.0

| Attribute | Details |
|-----------|---------|
| **Developer** | NASA, IBM, Forschungszentrum Julich (42 members, 12 institutions) |
| **Year** | 2024 (v2.0); 2023 (v1.0) |
| **Architecture** | Vision Transformer (ViT-L 300M params, ViT-H 600M params) with MAE pre-training |
| **What it does** | General-purpose geospatial FM: segmentation, classification, change detection, temporal analysis |
| **Input data** | NASA HLS (Harmonized Landsat Sentinel-2), 30m resolution, 6 bands: Blue, Green, Red, Narrow NIR, SWIR1, SWIR2 |
| **Temporal** | Multi-temporal via 3D patch embeddings and 3D positional encodings; supports time series input |
| **Pre-training** | MAE on 4.2M global time series samples, 400 epochs, with temporal + location embeddings (lat/lon + date via sinusoidal encoding) |
| **Performance** | GEO-Bench average: 75.6% (8% improvement over v1); Burn scar: 83.2% IoU, 98.1% mF1 |
| **Pre-fire use** | YES -- temporal embeddings can capture seasonal vegetation dynamics, land cover change pre-fire |
| **Post-fire use** | YES -- fine-tuned burn scar model available (Prithvi-EO-2.0-300M-BurnScars) |
| **Embedding use** | Extract encoder features from ViT backbone; use as input to downstream classifiers; TerraTorch toolkit supports this |
| **Availability** | Fully open source, Apache-2.0; Hugging Face (ibm-nasa-geospatial); TerraTorch fine-tuning toolkit |
| **Tiny variants** | Prithvi.tiny achieves 329 fps on iX10 satellite computing platform; runs on iPhone 16 Pro |

**Relevance to CAT Agent**: HIGH. The burn scar fine-tuned model is directly applicable. Encoder embeddings from pre-fire and post-fire imagery can be differenced for change detection. The 30m resolution limits building-level assessment but provides excellent landscape context.

---

### 2. Google DeepMind AlphaEarth Foundations

| Attribute | Details |
|-----------|---------|
| **Developer** | Google DeepMind |
| **Year** | 2025 (public release); embeddings available 2017-2025 |
| **Architecture** | Space Time Precision (STP) architecture: spatial self-attention + time-axial attention + convolutions with learned Laplacian pyramid rescaling; ~480M parameters (deployed variant) |
| **What it does** | Produces pre-computed global embeddings from multi-modal satellite data; functions as a "virtual satellite" |
| **Input data** | 10 sources: Sentinel-2 (optical), Sentinel-1 (SAR), Landsat 8/9, ALOS PALSAR (L-band SAR), Copernicus DEM, GEDI LiDAR canopy height, ERA5-Land climate, GRACE gravity, NLCD land cover, Wikipedia + GBIF text |
| **Resolution** | 10m per pixel globally |
| **Embedding** | 64-dimensional vectors constrained to unit hypersphere S^63; 64 bytes per pixel |
| **Pre-training** | Teacher-student framework with reconstruction loss, batch uniformity objective, consistency objective, text-contrastive learning; trained on 3+ billion observations |
| **Performance** | 23.9% average error reduction vs next-best approaches; outperforms SatCLIP, Prithvi, Clay across 15 mapping tasks |
| **Pre-fire use** | YES -- annual embeddings encode vegetation, terrain, climate, land use. CARTO workflow demonstrated wildfire risk prediction: areas that burned in 2024 had 10% higher risk index from embeddings |
| **Post-fire use** | YES via year-over-year embedding comparison (change detection) |
| **Embedding use** | Pre-computed, analysis-ready. Feed directly into Random Forest, XGBoost, or neural network classifiers. Available in Google Earth Engine as GOOGLE/SATELLITE_EMBEDDING/V1/ANNUAL |
| **Availability** | Free via Google Earth Engine and Google Cloud Storage; embeddings are pre-computed (no model inference needed) |

**Relevance to CAT Agent**: VERY HIGH. The most practical option for immediate use. Pre-computed 64-dim embeddings at 10m resolution globally, updated annually. Can directly replace hand-crafted GIS features (slope, canopy, fuel, etc.) in a damage prediction pipeline. The year-over-year differencing enables change detection without model fine-tuning.

---

### 3. IBM-ESA TerraMind

| Attribute | Details |
|-----------|---------|
| **Developer** | IBM and European Space Agency (ESA) via FAST-EO project |
| **Year** | 2025 |
| **Architecture** | Symmetric transformer encoder-decoder with dual-scale approach (token-level + pixel-level); modality-specific FSQ-VAEs for image tokenization; WordPiece tokenizer for sequence modalities |
| **What it does** | First any-to-any generative multimodal FM for EO; can generate one modality from another (e.g., optical from SAR) |
| **Input data** | 9 geospatial modalities from the TerraMesh dataset (9M spatiotemporally aligned samples) |
| **Pre-training** | 500 billion tokens; TiM (Think in Modalities) tuning for self-generating additional training data |
| **Performance** | Outperforms 12 other EO foundation models on PANGAEA benchmark by 8%+; awarded AGU 2025 Open Science Prize |
| **Pre-fire use** | YES -- multimodal generation can synthesize missing modalities for risk assessment |
| **Post-fire use** | YES -- change detection across modalities, particularly useful when cloud/smoke obscures optical imagery |
| **Embedding use** | Token-level and pixel-level representations can be extracted for downstream tasks |
| **Availability** | Open source, Apache-2.0; Hugging Face (ibm-esa-geospatial/TerraMind-1.0-base and TerraMind-1.0-large) |
| **Tiny variants** | TerraMind.tiny: 325 fps on satellite computing platform; runs on edge devices |

**Relevance to CAT Agent**: HIGH. The any-to-any generation is unique -- could generate optical predictions from SAR during smoke-obscured conditions. Best-performing model on standardized benchmarks.

---

### 4. Clay Foundation Model

| Attribute | Details |
|-----------|---------|
| **Developer** | Clay Foundation / Development Seed |
| **Year** | 2024 (v1.0/v1.5) |
| **Architecture** | Two-stage ViT: DynamicEmbedding meta-learner + ViT-B MAE with DINO teacher network; 632M total params (encoder 311M, decoder 15M, teacher 304M) |
| **What it does** | General-purpose EO embeddings: classification, segmentation, similarity search |
| **Input data** | Multi-sensor: Sentinel-2 (10 bands), Landsat (6 bands), NAIP (4 bands), LINZ (3 bands), Sentinel-1 SAR (2 bands), MODIS (7 bands) |
| **Resolution** | Varies by sensor (10m-500m); processes 156x256 pixel chips |
| **Embedding** | 768-dimensional vectors per image chip |
| **Pre-training** | MAE + DINO on 70M globally distributed chips; ViT-B encoder (dim=1024, depth=24, 16 heads, patch_size=8); 75% masking; ~100 epochs on 160 L4 GPUs |
| **Performance** | Training accuracy 98.5%; 0.9+ correlation coefficient on chip-level predictive tasks; matches larger architectures despite 86M effective encoder params |
| **Pre-fire use** | YES -- embeddings encode vegetation, urban structure, water bodies, land use without explicit feature engineering |
| **Post-fire use** | YES -- embedding comparison for change detection |
| **Embedding use** | 768-dim vectors capture high-level features; pre-computed global v0 embeddings available via Source Cooperative |
| **Availability** | Fully open source, Apache-2.0; GitHub (Clay-foundation/model); pre-computed embeddings on Source Cooperative |

**Relevance to CAT Agent**: HIGH. The DynamicEmbedding architecture handles any satellite sensor gracefully. 768-dim embeddings are richer than AlphaEarth's 64-dim but require model inference rather than pre-computed lookup.

---

### 5. SatCLIP

| Attribute | Details |
|-----------|---------|
| **Developer** | Microsoft Research |
| **Year** | 2023 (arXiv); 2025 (AAAI conference) |
| **Architecture** | Contrastive learning (CLIP-style) matching image encoder (ResNet/ViT-16) with spherical harmonics location encoder (Siren network) |
| **What it does** | Produces general-purpose location embeddings from satellite imagery; encodes what a location "looks like" |
| **Input data** | S2-100K dataset: 100,000 tiles of 256x256 pixel, 13-channel Sentinel-2 imagery, globally sampled |
| **Embedding** | 256-dimensional location embeddings (256-d default); inference requires only lat/lon coordinates |
| **Pre-training** | Contrastive learning matching image-location pairs from S2-100K; image encoder frozen except last projection layer |
| **Performance** | Air temperature R^2=0.91; Population density R^2=0.82; Biome classification 94.4% accuracy; outperforms 7 of 9 alternative location encoders |
| **Pre-fire use** | YES -- location embeddings implicitly encode terrain, vegetation, climate patterns correlated with fire risk |
| **Post-fire use** | NO -- produces static location embeddings, not temporal change detection |
| **Embedding use** | Given only lat/lon, outputs 256-dim embedding capturing all visual characteristics of that location; can replace lat/lon features in any ML pipeline |
| **Availability** | Open source; GitHub (microsoft/satclip); Hugging Face (microsoft/SatCLIP-ViT16-L40) |

**Relevance to CAT Agent**: MEDIUM-HIGH. Extremely efficient -- no imagery needed at inference time, just coordinates. Perfect for encoding location-dependent vulnerability features. Cannot detect temporal changes (pre/post fire), but excellent for static risk factors. Can be combined with temporal models.

---

### 6. TESSERA

| Attribute | Details |
|-----------|---------|
| **Developer** | University of Cambridge |
| **Year** | 2025 (CVPR 2026) |
| **Architecture** | Dual parallel Transformer encoders (one for Sentinel-1 SAR, one for Sentinel-2 MSI) with multi-head self-attention for temporal dependencies; Barlow Twins training |
| **What it does** | Pixel-wise embeddings from multi-modal EO time series; handles irregular observations and cloud gaps |
| **Input data** | Sentinel-1 C-band SAR + Sentinel-2 MSI multi-spectral; processes irregular time series |
| **Resolution** | 10m globally |
| **Embedding** | 128-dimensional latent representations per pixel |
| **Pre-training** | Barlow Twins with sparse random temporal sampling; global shuffling for spatial decorrelation; mix-based regulation for extreme sparsity |
| **Performance** | State-of-the-art across classification, segmentation, and regression tasks; demonstrated fire scar identification in California |
| **Pre-fire use** | YES -- temporal embeddings capture vegetation phenology, seasonal patterns |
| **Post-fire use** | YES -- explicitly demonstrated fire scar detection in California |
| **Embedding use** | 128-dim per-pixel embeddings; analysis-ready global annual coverage at 10m |
| **Availability** | Open source; GitHub (ucam-eo/tessera) |

**Relevance to CAT Agent**: HIGH. Handles the irregular temporal sampling problem (clouds, gaps) that plagues optical EO. Fire scar detection already demonstrated. 128-dim embeddings are a good balance of richness and efficiency.

---

### 7. SatMAE

| Attribute | Details |
|-----------|---------|
| **Developer** | Stanford Sustainability Lab |
| **Year** | 2022 (NeurIPS) |
| **Architecture** | ViT with Masked Autoencoder pre-training; independent temporal masking; spectral band grouping with positional encodings |
| **What it does** | Pre-training framework for temporal and multi-spectral satellite imagery |
| **Input data** | Multi-temporal, multi-spectral satellite imagery (demonstrated on fMoW and fMoW-Sentinel) |
| **Pre-training** | MAE with temporal embedding + independent masking across time; spectral bands encoded as groups with distinct positional encodings |
| **Performance** | Up to 7% improvement in supervised benchmarks; up to 14% improvement in land cover classification transfer |
| **Pre-fire use** | YES -- temporal pre-training captures seasonal dynamics |
| **Post-fire use** | YES -- change detection via temporal feature comparison |
| **Embedding use** | ViT encoder features can be extracted for downstream classification/segmentation |
| **Availability** | Open source; GitHub (sustainlab-group/SatMAE) |

**Relevance to CAT Agent**: MEDIUM. Important foundational work that influenced Prithvi, Clay, and others. More of a methodology than a production model. Consider using models that built on SatMAE's ideas (Prithvi, Clay) instead.

---

### 8. Scale-MAE

| Attribute | Details |
|-----------|---------|
| **Developer** | UC Berkeley (AI for Climate group) |
| **Year** | 2023 (ICCV) |
| **Architecture** | ViT MAE with GSD-based positional encoding + multi-band Laplacian-pyramid decoder |
| **What it does** | Scale-aware pre-training that explicitly encodes Ground Sample Distance (GSD); works across multiple resolutions |
| **Input data** | Multi-scale satellite/aerial imagery with known GSD |
| **Pre-training** | Masked reconstruction with scale-aware positional encoding; decodes low/high frequency images at different scales |
| **Performance** | 5.0% avg kNN classification improvement across 8 RS datasets; 0.9-3.8 mIoU improvement on SpaceNet building segmentation |
| **Pre-fire use** | YES -- multi-scale understanding critical for landscape + building analysis |
| **Post-fire use** | YES -- applicable to damage detection at multiple scales |
| **Embedding use** | Scale-aware embeddings can encode features from 0.3m building imagery and 30m landscape imagery in same representation space |
| **Availability** | Open source; GitHub |

**Relevance to CAT Agent**: MEDIUM-HIGH. The scale-awareness is critical for our use case where we need both building-level (sub-meter) and landscape-level (10-30m) features.

---

### 9. SSL4EO-S12 and SSL4EO-L

| Attribute | Details |
|-----------|---------|
| **Developer** | Technical University of Munich (S12); Microsoft Research, UIUC, others (L) |
| **Year** | 2022 (S12); 2023/2024 (L, NeurIPS) |
| **Architecture** | Multiple: MoCo-v2, DINO, MAE, data2vec pre-trained on the datasets; ResNet and ViT backbones |
| **What it does** | Provides large-scale pre-training datasets + pre-trained models for Sentinel and Landsat imagery |
| **Input data** | SSL4EO-S12: Sentinel-1 SAR + Sentinel-2 optical, multi-modal, multi-temporal. SSL4EO-L: Landsat (3 sensors, 2 product levels), 5M image patches |
| **Pre-training** | Self-supervised (SimCLR, MoCo-v2, DINO, MAE) on globally sampled imagery |
| **Performance** | SSL4EO-L: +4% OA and +5.1% mAP over ImageNet pre-training on EuroSAT-L and BigEarthNet-L |
| **Pre-fire use** | YES -- pre-trained encoders for landscape characterization |
| **Post-fire use** | YES -- change detection via feature comparison |
| **Embedding use** | Pre-trained backbones produce features for any downstream task |
| **Availability** | Open source; GitHub (zhu-xlab/SSL4EO-S12); datasets on Hugging Face |

**Relevance to CAT Agent**: MEDIUM. More of a pre-training resource than a final model. Useful if fine-tuning your own model on Sentinel/Landsat data for wildfire tasks.

---

### 10. SpectralGPT

| Attribute | Details |
|-----------|---------|
| **Developer** | Aerospace Information Research Institute, Chinese Academy of Sciences |
| **Year** | 2024 (IEEE TPAMI) |
| **Architecture** | 3D GPT with MAE; 600M+ parameters; processes 3D spectral-spatial tokens (8x8x3) |
| **What it does** | Spectral remote sensing FM handling varying image sizes, resolutions, time series, and regions |
| **Input data** | 1M+ spectral RS images; multi-spectral/hyperspectral; variable resolution and sensor |
| **Pre-training** | Progressive training with 3D token generation and multi-target reconstruction |
| **Performance** | EuroSAT: 99.21% accuracy; BigEarthNet-S2: 88.22% macro mAP |
| **Pre-fire use** | YES -- spectral analysis of vegetation stress, fuel moisture |
| **Post-fire use** | YES -- spectral change detection |
| **Embedding use** | Spectral-spatial features from encoder |
| **Availability** | Open source; GitHub |

**Relevance to CAT Agent**: MEDIUM. Strongest for spectral analysis tasks. Overkill if using standard multispectral (6-13 band) data, but valuable for hyperspectral applications.

---

### 11. SatlasNet / SatlasPretrain

| Attribute | Details |
|-----------|---------|
| **Developer** | Allen Institute for AI (AI2) |
| **Year** | 2023 (ICCV) |
| **Architecture** | Multi-task learning with temporal max pooling (up to 8 Sentinel-2 images) |
| **What it does** | Multi-task pre-training across 100+ tasks including building detection, land cover, crop classification |
| **Input data** | Sentinel-2 with temporal stacking; SatlasPretrain covers 7 task modalities |
| **Pre-training** | Supervised multi-task on SatlasPretrain dataset with labels across 100+ unique tasks |
| **Performance** | Strong generalization across diverse downstream tasks |
| **Pre-fire use** | YES -- building detection, land cover classification |
| **Post-fire use** | YES -- change detection capabilities |
| **Embedding use** | Multi-task features encode diverse geospatial knowledge |
| **Availability** | Open source; GitHub (allenai/satlaspretrain_models) |

**Relevance to CAT Agent**: MEDIUM. The multi-task pre-training including building detection is relevant. However, Sentinel-2 resolution limits building-level assessment.

---

### 12. MMEarth (MP-MAE)

| Attribute | Details |
|-----------|---------|
| **Developer** | Multiple institutions |
| **Year** | 2024 (ECCV) |
| **Architecture** | ConvNeXt V2 with Multi-Pretext Masked Autoencoder (MP-MAE); task-specific decoders |
| **What it does** | Multi-modal pre-training combining losses from multiple pretext tasks for general-purpose EO representations |
| **Input data** | 1.2M globally sampled locations with 12 aligned modalities per location |
| **Pre-training** | Multiple pretext tasks (reconstruction, prediction across modalities); 14 biomes coverage |
| **Performance** | Improved linear probing, label efficiency, and parameter efficiency vs single-modality pre-training |
| **Pre-fire use** | YES -- multi-modal representations include elevation, climate, vegetation |
| **Post-fire use** | YES -- transferable features for change detection |
| **Availability** | Open source; GitHub (vishalned/MMEarth-train) |

**Relevance to CAT Agent**: MEDIUM. Demonstrates that multi-modal pre-training improves downstream performance. Architecture ideas applicable even if using a different final model.

---

## Damage Assessment Models

### 13. xView2 Challenge Models

| Attribute | Details |
|-----------|---------|
| **Challenge** | xView2 Building Damage Assessment (hosted by DIU) |
| **Year** | 2019 (challenge); models actively used through 2025 |
| **Dataset** | xBD: 850,736 annotated buildings, 45,362 km^2, 9,168 pre/post-disaster image pairs (1024x1024), 6 disaster types including wildfire |
| **1st Place Architecture** | Ensemble of 4 Siamese U-Nets with ResNet34, SE-ResNeXt50, SeNet154, DPN92 backbones |
| **Training Strategy** | Two-stage: (1) building localization on pre-disaster images, (2) Siamese classification on pre+post pairs; Loss: Dice + Focal + CrossEntropy; Classes 2-4 sampled 2x |
| **Damage Classes** | 4 levels: No damage, Minor damage, Major damage, Destroyed |
| **Input Resolution** | Very high resolution (sub-meter) optical satellite imagery |
| **Performance** | Combined F1 of 0.66 (vs 0.28 baseline); used operationally for Australia and California wildfires |
| **Pre-fire use** | Building localization only |
| **Post-fire use** | YES -- primary purpose is post-disaster damage classification |
| **Embedding use** | Features from U-Net encoder can be extracted; Siamese architecture naturally produces change embeddings |
| **Availability** | Open source; GitHub (DIUx-xView/xView2_first_place, vdurnov/xview2_1st_place_solution) |

**Relevance to CAT Agent**: VERY HIGH. This is the gold standard for building damage assessment. The Siamese U-Net architecture and xBD dataset are directly applicable. Has been operationally deployed for California wildfire damage assessment.

---

### 14. SpaceNet Challenge Models

| Attribute | Details |
|-----------|---------|
| **Challenge** | SpaceNet 1-8 (multiple building detection challenges) |
| **Year** | 2016-2022 |
| **SpaceNet 8 Winner** | Swin Transformer backbone (ImageNet 22k pretrained) + UPerNet decoder |
| **Other Top Models** | U-Net with EfficientNet-B5/B6 encoders; SE-ResNeXt-50 encoder |
| **Input** | VHR satellite imagery (0.3-1m) |
| **Performance** | Progressive improvement; SpaceNet 4 specifically addresses off-nadir building detection |
| **Pre-fire use** | YES -- building footprint extraction is critical for pre-fire inventory |
| **Post-fire use** | Building footprints serve as mask for damage assessment |
| **Availability** | Open source; GitHub (SpaceNetChallenge) |

**Relevance to CAT Agent**: HIGH. Building footprint extraction is a prerequisite for building-level damage assessment. SpaceNet models provide the building detection stage.

---

### 15. MambaBDA

| Attribute | Details |
|-----------|---------|
| **Developer** | Academic research |
| **Year** | 2024-2025 |
| **Architecture** | Mamba state space model adapted for spatio-temporal building damage assessment |
| **What it does** | Building localization + damage grading from pre/post-disaster satellite pairs |
| **Input** | VHR satellite imagery (WorldView-3, sub-meter) |
| **Applied to** | 2025 Los Angeles Wildfire (Altadena): trained on xBD, applied to WorldView-3 pre/post imagery |
| **Performance** | Identified ~28% of Altadena buildings as Major/Destroyed; outperforms CNN and Transformer baselines on 5 benchmark datasets |
| **Damage Classes** | 4 levels: No damage, Minor, Major, Destroyed |
| **Pre-fire use** | Building localization only |
| **Post-fire use** | YES -- specifically demonstrated for wildfire damage assessment |
| **Availability** | Research code available |

**Relevance to CAT Agent**: HIGH. State-of-the-art architecture specifically validated on California wildfire building damage. Mamba architecture is more computationally efficient than Transformers for long sequences.

---

### 16. DeepDamageNet

| Attribute | Details |
|-----------|---------|
| **Developer** | Academic research |
| **Year** | 2024 |
| **Architecture** | Two-step CNN: (1) U-Net with ResNet-34 encoder for building segmentation, (2) twin-tower classification CNN for damage grading |
| **What it does** | Building damage segmentation and classification from pre/post-disaster image pairs |
| **Input** | VHR satellite imagery; pre-disaster + post-disaster pairs |
| **Performance** | Combined F1 = 0.66, surpassing xView2 baseline (F1 = 0.28) |
| **Disasters covered** | Earthquakes, tsunamis, floods, volcanic eruptions, wildfires, hurricanes |
| **Pre-fire use** | Building segmentation only |
| **Post-fire use** | YES -- multi-disaster building damage classification |
| **Availability** | Research publication |

**Relevance to CAT Agent**: MEDIUM. Useful architecture reference; the twin-tower approach for comparing pre/post imagery is well-validated.

---

### 17. RaVAEn

| Attribute | Details |
|-----------|---------|
| **Developer** | SpaceML / Oxford University / Microsoft Research |
| **Year** | 2022 (Nature Scientific Reports) |
| **Architecture** | Variational Auto-Encoder (VAE) for unsupervised change detection |
| **What it does** | Lightweight unsupervised change detection designed for on-board satellite deployment |
| **Input** | Multi-spectral satellite imagery (Sentinel-2) |
| **How it works** | Encodes imagery into latent space; compares representations from consecutive passes; novelty score from latent distance |
| **Performance** | Outperforms classical CV baseline by avg 18% AUPRC (27% for hurricane, 6% for fire scenarios) |
| **Pre-fire use** | NO -- requires pre/post comparison |
| **Post-fire use** | YES -- unsupervised fire scar detection without labeled data |
| **Embedding use** | VAE latent space naturally produces embeddings; latent distance is the change detection signal |
| **Availability** | Open source; GitHub (spaceml-org/RaVAEn); deployed on D-Orbit ION SCV004 satellite |
| **Unique feature** | 0.110s encoding time for 4.8x4.8 km^2 tiles; first ML model trained on-board a CubeSat |

**Relevance to CAT Agent**: MEDIUM. The unsupervised approach is valuable when labeled wildfire damage data is scarce. On-board deployment shows extreme efficiency. The 6% improvement for fire scenarios is lower than for other disaster types.

---

### 18. DamageCAT / DAHiTra

| Attribute | Details |
|-----------|---------|
| **Models** | DamageCAT (2025), DAHiTra (2023), DDNet (2025), ChangeMamba (2024) |
| **Architecture** | Various transformer and Mamba-based architectures for building damage assessment |
| **DAHiTra** | Hierarchical Transformer with U-Net architecture; multi-resolution spatial features with temporal difference in feature domain |
| **ChangeMamba** | Mamba-based; achieved 96.65% OA and 67.19% mIoU on BRIGHT dataset |
| **Key Innovation** | Task decoupling (separate building localization and damage classification) consistently outperforms coupled approaches |
| **Pre-fire use** | Building localization |
| **Post-fire use** | Damage classification from pre/post pairs |

**Relevance to CAT Agent**: MEDIUM-HIGH. These represent the latest architectures. ChangeMamba's top performance on BRIGHT benchmark is notable.

---

## Wildfire-Specific Models

### 19. FlameViT

| Attribute | Details |
|-----------|---------|
| **Developer** | Academic research |
| **Year** | 2024-2025 (v1-v3) |
| **Architecture** | Vision Transformer (ViT) adapted for wildfire detection in satellite imagery |
| **What it does** | Active wildfire detection and early smoke detection from satellite imagery |
| **Input** | Satellite imagery including Landsat-8 |
| **Performance** | Outperforms specialized CNNs on Landsat-8 wildfire detection datasets |
| **Pre-fire use** | Smoke detection for early warning |
| **Post-fire use** | Active fire detection and monitoring |
| **Availability** | GitHub (amanbasu/wildfire-detection) |

---

### 20. FireViTNet

| Attribute | Details |
|-----------|---------|
| **Year** | 2024 |
| **Architecture** | Hybrid model integrating ViT and CNNs for forest fire segmentation |
| **What it does** | Forest fire pixel-level segmentation |
| **Published** | Computers and Electronics in Agriculture (ScienceDirect) |

---

### 21. TS-SatFire Baselines

| Attribute | Details |
|-----------|---------|
| **Developer** | Academic research |
| **Year** | 2025 (Scientific Data) |
| **Dataset** | 179 US wildfires (2017-2021), 3,552 surface reflectance images, 71 GB |
| **Tasks** | (1) Active fire detection, (2) Daily burned area mapping, (3) Daily wildfire progression prediction |
| **Bands** | 6 bands including I1-I5 imagery bands + M11 moderate band; Band I4 (Medium IR) for fire detection |
| **Auxiliary data** | Weather, topography, land cover, fuel information |
| **Availability** | Kaggle + GitHub (zhaoyutim/TS-SatFire) |

**Relevance to CAT Agent**: HIGH. This is the most comprehensive wildfire-specific time series dataset. The 3-task structure maps well to our use case.

---

### 22. Prithvi-EO BurnScars

| Attribute | Details |
|-----------|---------|
| **Developer** | IBM / NASA |
| **Year** | 2024 |
| **Architecture** | Prithvi-EO-2.0-300M fine-tuned with segmentation decoder |
| **What it does** | Segments burned areas from HLS imagery |
| **Input** | HLS 512x512 chips, 6 bands, 30m resolution |
| **Training** | ~800 labeled chips from continental US; 150 epochs; weighted cross-entropy loss |
| **Performance** | 87.52% IoU (83.2% for burn scar class specifically); 5.6 point IoU improvement over v1.0 |
| **Pre-fire use** | NO -- detects existing burn scars |
| **Post-fire use** | YES -- direct burn scar delineation |
| **Availability** | Hugging Face (ibm-nasa-geospatial/Prithvi-EO-2.0-300M-BurnScars) |

**Relevance to CAT Agent**: VERY HIGH. Ready-to-use burn scar detection model. Can be applied immediately to post-fire HLS imagery.

---

## Vision Foundation Models Applied to EO

### 23. DINOv2 for Remote Sensing

| Attribute | Details |
|-----------|---------|
| **Developer** | Meta AI (original); multiple groups adapting for RS |
| **Year** | 2023 (DINOv2); 2024+ (RS adaptations) |
| **Architecture** | ViT self-supervised via self-distillation with no labels |
| **EO Applications** | Pre-trained on 0.5m RGB Maxar imagery; fine-tuned for canopy height, few-shot object detection, building detection |
| **Performance** | Strong discrimination for object types in satellite imagery; frozen backbone serves multiple tasks |
| **CloudFerro/ESA** | Global embeddings calculated for Sentinel-2 and Sentinel-1 at 10m resolution using DINOv2 and SigLIP |
| **Limitation** | Pre-trained on natural images; may underperform EO-specific models on multi-spectral tasks |
| **Pre-fire use** | YES -- feature extraction from pre-fire imagery |
| **Post-fire use** | YES -- feature extraction for change comparison |
| **Availability** | Open source; Hugging Face (facebook/dinov2); RS-specific variants on GitHub |

**Relevance to CAT Agent**: MEDIUM. Useful as a comparison baseline. The frozen-backbone approach is efficient but EO-specific models (Prithvi, Clay, AlphaEarth) consistently outperform DINOv2 on multi-spectral tasks.

---

### 24. SAM / SAM2 for Disaster Assessment

| Attribute | Details |
|-----------|---------|
| **Developer** | Meta AI (SAM); adapted by multiple groups for disaster assessment |
| **Year** | 2023 (SAM); 2024 (SAM2) |
| **Architecture** | Promptable segmentation model; ViPDE framework uses frozen SAM with Visual Prompt Generator for damage assessment |
| **What it does** | Zero-shot and promptable building segmentation from satellite/aerial imagery |
| **Applications** | Building footprint extraction, damage boundary delineation, refugee camp building identification |
| **Performance** | High precision for individual building delineation when prompted correctly |
| **Pre-fire use** | YES -- building footprint extraction for pre-fire inventory |
| **Post-fire use** | YES -- damaged building delineation with prompting |
| **Availability** | Open source; segment-geospatial (samgeo) library for GIS integration |

**Relevance to CAT Agent**: MEDIUM-HIGH. SAM2 is excellent for building footprint extraction, which is the first step in building-level damage assessment. ViPDE framework shows how to use SAM for pre/post comparison without full fine-tuning.

---

## Commercial / Operational Systems

### 25. ICEYE Wildfire Insights

| Attribute | Details |
|-----------|---------|
| **Developer** | ICEYE |
| **Type** | Commercial SAR-based building damage assessment |
| **Technology** | ML model analyzing SAR return pulse differences for destroyed vs intact buildings |
| **Resolution** | Sub-meter SAR from ICEYE constellation |
| **Output** | Binary classification (destroyed/undamaged) per building, delivered within 24 hours |
| **Advantage** | Works through smoke, clouds, at night -- critical during active wildfires |
| **2025 LA Fires** | Deployed for Palisades and Eaton fires when smoke grounded aerial assessment; >99% precision |
| **Pre-fire use** | NO -- requires post-disaster SAR |
| **Post-fire use** | YES -- primary use case |
| **Availability** | Commercial subscription; Esri ArcGIS Marketplace integration |

**Relevance to CAT Agent**: HIGH (as benchmark). Represents the operational gold standard for post-fire building damage assessment. Our model should aim to approach ICEYE's accuracy using open-source data.

---

### 26. ZestyAI Z-FIRE

| Attribute | Details |
|-----------|---------|
| **Developer** | ZestyAI |
| **Type** | Commercial property-level wildfire risk model |
| **Technology** | Gradient boosted machines trained on millions of insurance claims + satellite/aerial imagery + property features |
| **Features Used** | 2,000+ historical wildfires; vegetation, slope, elevation, building materials, defensible space, surrounding fuels (extracted via computer vision from aerial imagery) |
| **Resolution** | Individual property level |
| **Performance** | 94% of Palisades Fire area and 87% of Eaton Fire area identified as high/very high risk BEFORE the fires |
| **Pre-fire use** | YES -- primary purpose is pre-fire risk scoring |
| **Post-fire use** | NO -- risk model, not damage assessment |
| **Availability** | Commercial; filing-ready in California (approved under PRID process) |

**Relevance to CAT Agent**: VERY HIGH (as validation target). Z-FIRE proves that pre-fire satellite features CAN predict building damage. Their approach combines hand-crafted features (vegetation, slope) with computer vision features (roof material, defensible space) -- exactly the hybrid approach our model should consider.

---

### 27. Cape Analytics Defensible Space

| Attribute | Details |
|-----------|---------|
| **Developer** | Cape Analytics |
| **Type** | Commercial aerial imagery analytics for wildfire risk |
| **Technology** | Computer vision on 6cm resolution aerial imagery |
| **Features Detected** | Roof condition, roof covering, tree overhang, distance to nearest vegetation, fuel load in multiple radial zones, vegetation clearance |
| **Coverage** | Continental US at property level (via Maxar integration) |
| **Pre-fire use** | YES -- defensible space scoring, vegetation encroachment, structure-to-structure distance |
| **Post-fire use** | NO -- risk assessment, not damage detection |
| **Availability** | Commercial API |

**Relevance to CAT Agent**: HIGH (feature inspiration). Cape Analytics demonstrates which property-level features matter most: defensible space (0-2m vegetation clearance), roof material, fuel density by zone. These features could be approximated from satellite data or extracted from aerial imagery in our pipeline.

---

### 28. Esri ArcGIS Pretrained Models

| Attribute | Details |
|-----------|---------|
| **Developer** | Esri |
| **Type** | Library of 75+ pretrained GeoAI models |
| **Wildfire Models** | Wildfire Delineation (Sentinel-2), Damage Assessment (drone/aerial), Wildfire Detection/Classification |
| **Damage Assessment** | Trained on LADI v2 dataset (10,000+ aerial images); 95% accuracy on Lahaina wildfire |
| **Input** | Varies: Sentinel-2 for wildfire delineation, drone/aerial for building damage |
| **Pre-fire use** | Limited -- mainly post-event |
| **Post-fire use** | YES -- operational damage assessment workflow |
| **Availability** | ArcGIS Living Atlas; requires ArcGIS Pro license |

**Relevance to CAT Agent**: MEDIUM. Useful as operational comparison. The 95% accuracy on Lahaina demonstrates achievable performance.

---

## Key Datasets and Benchmarks

| Dataset | Year | Size | Resolution | Type | Wildfire Included |
|---------|------|------|------------|------|-------------------|
| **xBD** | 2019 | 850K buildings, 45K km^2 | Sub-meter | Pre/post damage pairs | YES |
| **BRIGHT** | 2025 | 384K buildings, 14 regions | 0.3-1m | Multi-modal (optical+SAR) | YES (Maui 2023) |
| **TS-SatFire** | 2025 | 179 fires, 3,552 images | VIIRS bands | Time series | YES (entire dataset) |
| **HLS Burn Scars** | 2023 | ~800 chips | 30m | Segmentation masks | YES |
| **GEO-Bench** | 2023 | 12 datasets | Various | Classification + segmentation | Some |
| **PANGAEA** | 2024 | Multiple datasets | Various | Multi-task benchmark | Wildfire mapping included |
| **GEO-Bench-2** | 2025 | 19 datasets | Various | 5 capability groups | Burn scar detection |
| **SpaceNet 1-8** | 2016-22 | Multiple cities | Sub-meter | Building footprints | NO |
| **SSL4EO-S12** | 2022 | Large-scale | 10m | Self-supervised | NO |
| **SSL4EO-L** | 2023 | 5M patches | 30m | Self-supervised (Landsat) | NO |
| **SatlasPretrain** | 2023 | 100+ tasks | 10m | Multi-task | NO |
| **S2-100K** | 2023 | 100K tiles | 10m | Contrastive pre-training | NO |
| **MMEarth** | 2024 | 1.2M locations, 12 modalities | Various | Multi-modal pre-training | NO |

---

## Critical Analysis

### Can Satellite Embeddings Capture Building Vulnerability BEFORE a Fire?

**YES -- with important caveats.**

#### Evidence FOR pre-fire vulnerability from satellite embeddings:

1. **ZestyAI Z-FIRE** (commercial): Correctly identified 94% of Palisades Fire impact area and 87% of Eaton Fire impact area as high/very high risk BEFORE the fires occurred. Uses satellite + aerial imagery features including vegetation, slope, defensible space, building materials.

2. **AlphaEarth + CARTO workflow**: Areas that burned in California in 2024 had 10% higher risk index on average when scored using AlphaEarth satellite embeddings + Random Forest classifier trained on 2021-2023 burn data.

3. **Research findings**: Vegetation within 0-2m of buildings is the strongest predictor of building survival during wildfire (PlanetScope 3m imagery study). NDVI, percent tree cover, and distance to buildings consistently correlate with building loss.

#### What embeddings CAN capture pre-fire:
- Vegetation density and type (fuel load proxy)
- Terrain slope and aspect (fire spread dynamics)
- Urban density and building spacing (conflagration risk)
- Seasonal vegetation phenology (moisture content proxy)
- Land use/land cover context (WUI identification)
- Climate patterns (drought, temperature, wind exposure)

#### What embeddings CANNOT capture without VHR/aerial data:
- Roof material (metal vs wood shake) -- requires <1m resolution
- Defensible space compliance (0-2m zone) -- requires <3m resolution
- Vent screening and ember resistance features
- Interior building construction
- Individual tree species identification at property level

#### Resolution hierarchy for pre-fire vulnerability features:

| Feature | Min Resolution | Available From |
|---------|---------------|----------------|
| Regional fire regime / climate | 1 km | AlphaEarth, ERA5 |
| Vegetation type / fuel model | 30m | Prithvi, HLS, LANDFIRE |
| Canopy cover density | 10m | AlphaEarth, Sentinel-2, TESSERA |
| Terrain slope/aspect | 10-30m | DEM (embedded in AlphaEarth) |
| Building footprint detection | 1-5m | SpaceNet models, SAM2 |
| Defensible space (Zone 1) | 1-3m | Planet, aerial, Cape Analytics |
| Roof material classification | 0.3-0.6m | Maxar, NAIP, Cape Analytics |

---

## Resolution Requirements for Building-Level Assessment

### The Resolution Gap

Most foundation models (Prithvi, Clay, TESSERA, AlphaEarth) operate at **10-30m resolution** from Sentinel-2 / Landsat. Building-level assessment requires **0.3-1m resolution** from VHR sources.

### Recommended Multi-Resolution Strategy

| Scale | Resolution | Models/Data | Purpose |
|-------|-----------|-------------|---------|
| **Landscape** | 10-30m | AlphaEarth embeddings, Prithvi, TESSERA | Fire risk context, fuel load, terrain, climate |
| **Neighborhood** | 1-5m | Planet, NAIP, SpaceNet models | Building density, street layout, vegetation proximity |
| **Building** | 0.3-1m | Maxar WorldView, Capella SAR, xView2 models | Individual damage assessment, roof type, footprint |

### For POST-fire damage assessment:
- **0.3-1m optical** (Maxar WorldView-3): Required for individual building damage grading
- **Sub-meter SAR** (ICEYE, Capella): Required for through-smoke/cloud assessment
- **Foundation models at 10m**: Sufficient for burn perimeter delineation, NOT for building-level damage

### For PRE-fire vulnerability assessment:
- **10-30m foundation model embeddings**: Sufficient for landscape-level risk factors (vegetation, terrain, climate)
- **1-5m imagery**: Needed for building-level features (defensible space, proximity)
- **Combination**: Landscape embeddings as context features + building-level features = comprehensive vulnerability model

---

## Foundation Model Embeddings vs Hand-Crafted GIS Features

### Traditional Hand-Crafted Features for Wildfire Risk

| Feature | Source | Typical Resolution |
|---------|--------|-------------------|
| Slope/Aspect | DEM | 10-30m |
| Canopy cover % | NLCD/LANDFIRE | 30m |
| Fuel model (13/40 classes) | LANDFIRE | 30m |
| NDVI (vegetation greenness) | Sentinel-2/Landsat | 10-30m |
| Distance to WUI boundary | Manual/Census | Variable |
| Fire weather index | RAWS/gridded | 1-4 km |
| Soil moisture | SMAP/modeled | 1-9 km |
| Building density | Census/OSM | Variable |
| Historical fire frequency | MTBS/NIFC | 30m |
| Drought index | PDSI/SPI | 4 km |

### Can Embeddings Replace These?

**Largely YES.** Evidence:

1. **AlphaEarth 64-dim embeddings** encode optical, radar, thermal, elevation, climate, gravity, canopy height, and land cover into a single vector. The training data explicitly includes Copernicus DEM (slope), GEDI (canopy height), ERA5-Land (climate/weather), and NLCD (land cover) -- most hand-crafted features are already embedded.

2. **CARTO validation**: Random Forest trained on AlphaEarth embeddings alone achieved meaningful wildfire risk discrimination without ANY hand-crafted features.

3. **Research consensus**: GFMs pre-trained on spectrally diverse data demonstrate 4-5% higher OA/mAP versus ImageNet-pretrained models for geospatial tasks, indicating the embeddings capture domain-relevant information.

### Recommended Hybrid Approach

Rather than pure replacement, **augment** foundation model embeddings with:

| Keep as Explicit Feature | Why |
|--------------------------|-----|
| Distance to nearest structure | Precise metric not well-captured at 10m |
| Days since last rainfall | Real-time; embeddings are annual |
| Current wind speed/direction | Real-time weather |
| Roof material (if available) | Sub-pixel feature |
| Defensible space score | Property-level detail |

| Replace with Embeddings | Why |
|--------------------------|-----|
| Slope/aspect | Already encoded in AlphaEarth (from DEM) |
| Canopy cover | Already encoded (from GEDI + optical) |
| Fuel model | Implicitly captured by vegetation spectral signature |
| NDVI | Directly encoded in spectral embeddings |
| Land cover type | Explicitly included in AlphaEarth training |
| Soil moisture proxy | Climate data in AlphaEarth embeddings |
| Historical fire regime | Temporal embedding differences capture recovery |

**Net result**: 64-dim AlphaEarth embedding + 5 explicit real-time/property features replaces 10+ hand-crafted GIS features while adding information content.

---

## Recommended Architecture for CAT Agent

Based on this research, here is the recommended multi-model architecture for building-level wildfire damage prediction:

### Tier 1: Pre-Fire Vulnerability Scoring (run continuously)

```
Input: Building location (lat/lon) + Building footprint
  |
  v
[AlphaEarth 64-dim embedding] --- landscape context (vegetation, terrain, climate, fuel)
  +
[SatCLIP 256-dim embedding] --- location-dependent environmental characteristics
  +
[Property-level features] --- defensible space, roof type, building spacing
  |
  v
[XGBoost / Gradient Boosted Trees] --> Vulnerability Score (0-100)
```

### Tier 2: Post-Fire Damage Assessment (run after fire event)

```
Input: Pre-fire + Post-fire satellite imagery
  |
  v
[Prithvi-EO BurnScars] --- burn perimeter delineation (30m, HLS)
  +
[xView2 Siamese U-Net / MambaBDA] --- building-level damage grading (sub-meter, VHR)
  +
[TESSERA temporal diff] --- landscape change detection (10m, Sentinel)
  |
  v
[Ensemble classifier] --> Damage Grade per Building (No damage / Minor / Major / Destroyed)
```

### Tier 3: Rapid Assessment (during active fire, smoke conditions)

```
Input: SAR imagery (Sentinel-1 or commercial)
  |
  v
[TerraMind cross-modal] --- generate optical estimate from SAR
  +
[RaVAEn latent distance] --- unsupervised change detection
  |
  v
[Binary classifier] --> Likely Destroyed (Y/N)
```

### Embedding Fusion Strategy

For the CAT Agent damage prediction pipeline, concatenate:

```
Feature vector = [
  AlphaEarth_64dim,      # landscape context
  SatCLIP_256dim,        # location characteristics
  property_features_N,   # defensible space, roof, etc.
  temporal_delta_K,      # pre/post embedding difference
] --> Total: 320 + N + K dimensions
```

This replaces the need for: slope raster, aspect raster, NDVI time series, fuel model lookup, canopy cover layer, land cover classification, climate zone lookup, soil type, distance-to-WUI calculation, and historical fire frequency analysis.

---

## Sources

### Foundation Models
- [NASA Prithvi EO Expanded Model](https://science.nasa.gov/science-research/ai-geospatial-model-earth/)
- [Prithvi-EO-2.0 Paper (arXiv)](https://arxiv.org/abs/2412.02732)
- [Prithvi-EO-2.0 GitHub](https://github.com/NASA-IMPACT/Prithvi-EO-2.0)
- [Prithvi BurnScars on Hugging Face](https://huggingface.co/ibm-nasa-geospatial/Prithvi-EO-2.0-300M-BurnScars)
- [IBM Prithvi2 Blog](https://research.ibm.com/blog/prithvi2-geospatial)
- [AlphaEarth Foundations Blog (DeepMind)](https://deepmind.google/blog/alphaearth-foundations-helps-map-our-planet-in-unprecedented-detail/)
- [AlphaEarth Paper (arXiv)](https://arxiv.org/html/2507.22291v1)
- [AlphaEarth Satellite Embedding Dataset (Earth Engine)](https://developers.google.com/earth-engine/datasets/catalog/GOOGLE_SATELLITE_EMBEDDING_V1_ANNUAL)
- [AlphaEarth Embeddings 2025 (Google Earth Blog)](https://medium.com/google-earth/alphaearth-foundations-satellite-embeddings-a-look-at-our-planet-in-2025-f23349370399)
- [TerraMind GitHub (IBM)](https://github.com/IBM/terramind)
- [TerraMind Paper (arXiv)](https://arxiv.org/abs/2504.11171)
- [TerraMind Blog (IBM Research)](https://research.ibm.com/blog/terramind-esa-earth-observation-model)
- [Prithvi/TerraMind Tiny Models (IBM Research)](https://research.ibm.com/blog/terramind-prithvi-tiny-small-models-geospatial)
- [Clay Foundation Model Documentation](https://clay-foundation.github.io/model/)
- [Clay v1.5 Specification](https://clay-foundation.github.io/model/release-notes/specification.html)
- [Clay GitHub](https://github.com/Clay-foundation/model)
- [SatCLIP Paper (arXiv)](https://arxiv.org/abs/2311.17179)
- [SatCLIP GitHub (Microsoft)](https://github.com/microsoft/satclip)
- [SatCLIP on Hugging Face](https://huggingface.co/microsoft/SatCLIP-ViT16-L40)
- [TESSERA Paper (arXiv/CVPR26)](https://arxiv.org/abs/2506.20380)
- [TESSERA GitHub](https://github.com/ucam-eo/tessera)
- [SatMAE Paper (NeurIPS 2022)](https://arxiv.org/abs/2207.08051)
- [SatMAE GitHub](https://github.com/sustainlab-group/SatMAE)
- [Scale-MAE Paper (ICCV 2023)](https://ai-climate.berkeley.edu/scale-mae-website/)
- [SSL4EO-S12 Paper](https://arxiv.org/abs/2211.07044)
- [SSL4EO-S12 GitHub](https://github.com/zhu-xlab/SSL4EO-S12)
- [SSL4EO-L Paper (NeurIPS 2023)](https://arxiv.org/abs/2306.09424)
- [SpectralGPT Paper (IEEE TPAMI)](https://arxiv.org/abs/2311.07113)
- [SatlasPretrain (Allen AI)](https://allenai.org/blog/satlaspretrain-models-foundation-models-for-satellite-and-aerial-imagery-1679ebe4bbfb)
- [MMEarth Paper (ECCV 2024)](https://arxiv.org/abs/2405.02771)

### Damage Assessment Models
- [xView2 1st Place Solution GitHub](https://github.com/DIUx-xView/xView2_first_place)
- [xView2 Alternative Implementation](https://github.com/michal2409/xView2)
- [xView2 Challenge (IBM)](https://www.ibm.com/think/insights/the-xview2-ai-challenge)
- [SpaceNet Challenge Datasets](https://spacenet.ai/datasets/)
- [SpaceNet 8 Winning Approaches](https://medium.com/@SpaceNet_Project/spacenet-8-a-closer-look-at-the-winning-approaches-75ff4033bf53)
- [MambaBDA for LA Wildfire](https://www.mdpi.com/2075-5309/15/22/4019)
- [DeepDamageNet Paper](https://arxiv.org/abs/2405.04800)
- [DisasterAdaptiveNet](https://www.sciencedirect.com/science/article/pii/S1569843225004030)
- [RaVAEn Paper (Nature Scientific Reports)](https://www.nature.com/articles/s41598-022-19437-5)
- [RaVAEn GitHub](https://github.com/spaceml-org/RaVAEn)
- [BRIGHT Dataset Paper](https://arxiv.org/abs/2501.06019)
- [BRIGHT GitHub](https://github.com/ChenHongruixuan/BRIGHT)
- [DAHiTra Paper](https://arxiv.org/abs/2208.02205)
- [ChangeMamba Paper](https://arxiv.org/html/2404.03425v7)

### Wildfire-Specific
- [FlameViT](https://www.preprints.org/manuscript/202408.1363/v2)
- [TS-SatFire Dataset (Scientific Data)](https://www.nature.com/articles/s41597-025-06271-3)
- [TS-SatFire GitHub](https://github.com/zhaoyutim/TS-SatFire)
- [ViT Wildfire Damage Classifier](https://www.mdpi.com/2571-6255/7/4/133)
- [Wildfire Risk Prediction Survey](https://arxiv.org/html/2405.01607v5)
- [Deep Learning for Wildfire (Remote Sensing)](https://www.sciencedirect.com/science/article/pii/S0924271625002217)

### Vision Foundation Models for EO
- [DINOv2 for Remote Sensing](https://github.com/chagmgang/dinov2-remote-sensing)
- [CloudFerro Global EO Embeddings](https://cloudferro.com/ai/global-ai-embeddings-in-earth-observation/)
- [SAM for Remote Sensing](https://samgeo.gishub.org/)
- [ViPDE (Visual Prompt Damage Evaluation)](https://www.mdpi.com/2072-4292/17/10/1664)

### Commercial Systems
- [ICEYE Wildfire Insights](https://www.iceye.com/solutions/insurance/wildfire-insights)
- [ICEYE LA Fires Precision](https://www.iceye.com/blog/observed-data-with-precision-los-angeles-wildfires)
- [ZestyAI Z-FIRE](https://zesty.ai/products/wildfire)
- [ZestyAI Model Deep Dive](https://zesty.ai/resource/model-deep-dive)
- [ZestyAI California Filing](https://zesty.ai/resource/wildfire-risk-model-available-for-california-rate-filings)
- [Cape Analytics Defensible Space](https://capeanalytics.com/resources/cape-analytics-unveils-defensible-space-intelligence-for-wildfire-risk/)
- [Esri Pretrained Disaster Models](https://www.esri.com/arcgis-blog/products/arcgis-pro/public-safety/new-pretrained-geospatial-ai-models-for-disaster-response/)
- [Esri Lahaina Damage Assessment](https://www.esri.com/about/newsroom/arcuser/lahaina/)

### Benchmarks and Surveys
- [GEO-Bench-2 Paper](https://arxiv.org/abs/2511.15658)
- [PANGAEA Benchmark Paper](https://arxiv.org/abs/2412.04204)
- [PANGAEA GitHub](https://github.com/VMarsocci/pangaea-bench)
- [PhilEO Bench Paper](https://arxiv.org/abs/2401.04464)
- [Survey of Multimodal GFMs](https://arxiv.org/abs/2510.22964)
- [CARTO + AlphaEarth Wildfire Workflow](https://carto.com/blog/google-alphaearth-foundations-in-carto)
- [Defensible Space and Building Loss Study](https://www.sciencedirect.com/science/article/abs/pii/S0169204625001288)
- [AlphaEarth Explorations (Element 84)](https://element84.com/machine-learning/exploring-alphaearth-embeddings/)

### Pre-fire Vulnerability Research
- [Building-Level Tree Cover Change in WUI](https://pubmed.ncbi.nlm.nih.gov/40163917/)
- [InSAR Building Damage Assessment (Palisades 2025)](https://www.sciencedirect.com/science/article/abs/pii/S2212420925006338)
- [LA Wildfires Multi-Modal Analysis](https://arxiv.org/abs/2501.17880)
- [Wildfire Susceptibility ML Framework](https://www.mdpi.com/2076-3417/15/22/12188)

---

## Related Documents

- [[BUILDING_DAMAGE_FEATURES_RESEARCH]] — Hand-crafted features that foundation model embeddings can augment or replace (Section: Embeddings vs Hand-Crafted)
- [[DOMAIN_MASTERY_WUI_DAMAGE_PREDICTION]] — Agent architecture where these foundation models serve as the embedding backbone for vulnerability scoring
- [[WILDFIRE_DATA_SOURCES_INVENTORY]] — Data sources (Sentinel-2, Landsat, DEM) that foundation models are pre-trained on and can consume
- [[EXISTING_SYSTEMS_COMPETITIVE_RESEARCH]] — Commercial systems (ICEYE Wildfire Insights, ZestyAI, Cape Analytics, Esri) that use these models operationally
- [[ICEYE_COMPETITIVE_ANALYSIS]] — ICEYE's SAR satellite constellation relevant to SAR-based foundation models (TerraMind, RaVAEn)
- [[NIST_WUI_FIRE_PHYSICS_RESEARCH]] — Ground truth data (NIST Camp Fire) for validating model predictions against forensic damage assessments
- [[WILDFIRE_SCIENCE_DOMAIN_MASTERY]] — Fire physics knowledge that informs which spectral/spatial features foundation models should capture
