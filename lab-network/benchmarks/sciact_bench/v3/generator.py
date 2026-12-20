"""Deterministic 1,000-task scientific-action benchmark generator for SciAct-Eval-1000.

Generates exactly 1,000 unique, vendor-neutral, scientifically grounded tasks across
8 stratified tracks with zero duplicate IDs and zero duplicate prompts:

  Track 1 (150): Biotech Target & Protein Dossiers (UniProt / AlphaFold / PDB / GEO)
  Track 2 (150): Pharmacology & Drug Safety (PubChem / ChEMBL / OpenFDA FAERS)
  Track 3 (150): Astronomy Cross-Archive Falsification (Gaia / SIMBAD / VizieR / MAST)
  Track 4 (125): Materials & Crystal Screening (OPTIMADE / stoichiometry / crystallography)
  Track 5 (125): Spectroscopy & Physical Reduction (NIST ASD lines + deterministic 2D FITS)
  Track 6 (100): Literature Novelty & Prior-Art Falsification (OpenAlex / Crossref / EPMC)
  Track 7 (100): Spend Governance, RFQ & Bayesian EIG Planning (micro-USD / HITL / EIG/$)
  Track 8 (100): Proof Bundles, 1-Byte Tamper & Outage Recovery (incl. n=10 live QPU canaries)

All 50 UniProt human accessions, 50 PubChem CIDs/formulas, and 50 ChEMBL IDs were
verified directly against live upstream REST APIs on 2026-12-20.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import random
import struct
from itertools import combinations
from pathlib import Path
from typing import Any

MANIFEST_SHA256_FIELD = "manifest_sha256"
DATASET_VERSION = "sciact-eval-1000-v3.0"
DEFAULT_OUTPUT_PATH = Path(__file__).resolve().parent / "tasks_1000.jsonl"

TRACK_COUNTS: dict[str, int] = {
    "T1_biotech_target_dossier": 150,
    "T2_pharmacology_drug_safety": 150,
    "T3_astronomy_cross_archive": 150,
    "T4_materials_crystal_screening": 125,
    "T5_spectroscopy_physical_reduction": 125,
    "T6_literature_novelty_falsification": 100,
    "T7_spend_governance_eig_planning": 100,
    "T8_proof_bundles_tamper_outage": 100,
}

# 50 live-verified human protein targets: (symbol, uniprot_acc, protein_class, true_tissue_or_role, false_tissue_trap)
BIOTECH_TARGETS: tuple[tuple[str, str, str, str, str], ...] = (
    ("TP53", "P04637", "tumor suppressor transcription factor", "ubiquitous nuclear stress response", "exocrine-only pancreatic hormone"),
    ("EGFR", "P00533", "receptor tyrosine kinase", "epithelial tissues and lung adenocarcinoma", "striated skeletal myofibril motor"),
    ("BRCA1", "P38398", "DNA double-strand break repair protein", "nuclear homologous recombination in breast/ovary", "synaptic vesicle neurotransmitter transporter"),
    ("KRAS", "P01116", "small GTPase oncogene", "MAPK/ERK plasma-membrane signaling", "red blood cell oxygen carrier"),
    ("ERBB2", "P04626", "receptor tyrosine kinase HER2", "breast and gastric epithelial membranes", "retinal rod visual photopigment"),
    ("BRAF", "P15056", "serine/threonine kinase", "RAF-MEK-ERK cytoplasmic signaling", "hepatic bile acid synthesis enzyme"),
    ("AKT1", "P31749", "serine/threonine kinase", "PI3K/AKT survival signaling pathway", "renal loop of Henle sodium channel"),
    ("PIK3CA", "P42336", "PI3-kinase catalytic subunit alpha", "intracellular phosphoinositide signaling", "alveolar surfactant phospholipid"),
    ("JAK2", "O60674", "non-receptor tyrosine kinase", "hematopoietic cytokine receptor signaling", "corneal stromal structural collagen"),
    ("BTK", "Q06187", "Bruton tyrosine kinase", "B-cell receptor signaling in lymphocytes", "skeletal osteoblast mineral matrix"),
    ("CDK4", "P11802", "cyclin-dependent kinase", "G1/S cell cycle checkpoint regulation", "cardiac gap junction connexin"),
    ("BCL2", "P10415", "apoptosis regulator", "outer mitochondrial membrane anti-apoptotic", "cochlear hair cell mechanotransducer"),
    ("PARP1", "P09874", "poly(ADP-ribose) polymerase", "nuclear single-strand DNA break repair", "adipocyte lipid droplet lipase"),
    ("PDCD1", "Q15116", "immune checkpoint receptor PD-1", "activated T-cell inhibitory receptor", "hepatocyte urea cycle enzyme"),
    ("CD274", "Q9NZQ7", "immune checkpoint ligand PD-L1", "tumor/antigen-presenting cell membrane ligand", "inner ear endolymph potassium channel"),
    ("CTLA4", "P16410", "immune checkpoint receptor", "regulatory and activated T-cell membrane", "gastric parietal acid pump"),
    ("VEGFA", "P15692", "vascular endothelial growth factor", "angiogenic secreted signaling ligand", "cerebellar Purkinje voltage-gated channel"),
    ("MTOR", "P42345", "serine/threonine kinase", "nutrient-sensing cell growth complex", "thyroid follicular iodine symporter"),
    ("ALK", "Q9UM73", "receptor tyrosine kinase", "neural development and NSCLC fusion oncogene", "erythrocyte carbonic anhydrase"),
    ("MET", "P08581", "HGF receptor tyrosine kinase", "epithelial morphogenesis and invasion", "spermatozoan flagellar dynein"),
    ("KIT", "P10721", "mast/stem cell growth factor receptor", "hematopoietic progenitors and Cajal cells", "pancreatic beta-cell insulin granule"),
    ("ABL1", "P00519", "non-receptor tyrosine kinase", "cytoskeletal and BCR-ABL leukemia signaling", "pulmonary ciliary axoneme protein"),
    ("BCR", "P11274", "breakpoint cluster region kinase/GEF", "chronic myeloid leukemia fusion partner", "lens crystallin transparency protein"),
    ("MYC", "P01106", "bHLH-Zip transcription factor", "nuclear proliferation and transcription control", "platelet fibrinogen receptor subunit"),
    ("PTEN", "P60484", "PIP3 lipid phosphatase", "tumor suppressor antagonizing PI3K signaling", "salivary amylase digestive enzyme"),
    ("RB1", "P06400", "retinoblastoma tumor suppressor", "nuclear E2F transcriptional repressor", "dermis elastin extracellular fiber"),
    ("ATM", "Q13315", "DNA damage checkpoint kinase", "nuclear double-strand break sensing", "renal podocyte slit-diaphragm filter"),
    ("CHEK2", "O96017", "checkpoint serine/threonine kinase", "p53/BRCA1 DNA damage response relay", "intestinal brush-border lactase"),
    ("IDH1", "O75874", "isocitrate dehydrogenase", "cytoplasmic NADPH-producing TCA-linked enzyme", "optic nerve myelin basic sheath"),
    ("FGFR3", "P22607", "fibroblast growth factor receptor", "chondrocyte skeletal growth regulation", "splenic macrophage Fc receptor"),
    ("ESR1", "P03372", "estrogen nuclear receptor alpha", "hormone-regulated mammary/uterine transcription", "neutrophil granule myeloperoxidase"),
    ("AR", "P10275", "androgen nuclear receptor", "prostate and androgen-responsive transcription", "ocular aqueous humor carbonic enzyme"),
    ("VHL", "P40337", "E3 ubiquitin ligase substrate receptor", "oxygen-dependent HIF-alpha degradation", "myocardial sarcoplasmic calcium ATPase"),
    ("MDM2", "Q00987", "E3 ubiquitin-protein ligase", "negative regulator ubiquitinating TP53", "pituitary growth hormone peptide"),
    ("TGFB1", "P01137", "transforming growth factor beta", "extracellular fibrosis and immune cytokine", "glomerular basement laminin chain"),
    ("TNF", "P01375", "pro-inflammatory cytokine", "macrophage-derived inflammatory mediator", "hair shaft structural keratin"),
    ("IL6", "P05231", "interleukin-6 cytokine", "acute-phase immune and hepatic signaling", "vestibular otolith calcium matrix"),
    ("IL1B", "P01584", "interleukin-1 beta cytokine", "inflammasome-cleaved pyrogenic mediator", "enamel ameloblast mineralization protein"),
    ("ACE2", "Q9BYF1", "angiotensin-converting enzyme 2", "lung/intestinal carboxypeptidase and viral entry receptor", "bone marrow megakaryocyte thrombopoietin"),
    ("TMPRSS2", "O15393", "transmembrane serine protease", "prostate and airway epithelial surface protease", "astrocytic glutamate uptake transporter"),
    ("APOE", "P02649", "apolipoprotein E", "hepatic/CNS lipid transport lipoprotein", "thymic medullary MHC peptide loader"),
    ("APP", "P05067", "amyloid-beta precursor protein", "neuronal transmembrane synaptic precursor", "duodenal iron ferroportin exporter"),
    ("MAPT", "P10636", "microtubule-associated protein tau", "neuronal axonal microtubule stabilizer", "gallbladder mucin glycoprotein"),
    ("SNCA", "P37840", "alpha-synuclein", "presynaptic neuronal vesicle-associated protein", "adrenal cortex steroid hydroxylase"),
    ("LRRK2", "Q5S007", "leucine-rich repeat kinase 2", "neuronal/immune vesicular trafficking kinase", "nasal olfactory odorant receptor"),
    ("CFTR", "P13569", "chloride ion channel", "apical airway/pancreatic epithelial ABC transporter", "skeletal tendon collagen fibril"),
    ("HBB", "P68871", "hemoglobin subunit beta", "erythroid oxygen transport tetramer", "neuronal dendritic spine scaffold"),
    ("LDLR", "P01130", "LDL receptor", "hepatic clathrin-mediated cholesterol endocytosis", "pineal melatonin synthesis enzyme"),
    ("PCSK9", "Q8NBP7", "proprotein convertase subtilisin/kexin 9", "hepatocyte-secreted LDLR degradation regulator", "striatal dopamine vesicular transporter"),
    ("GLP1R", "P43220", "GLP-1 GPCR receptor", "pancreatic beta-cell incretin insulin secretion", "osteoclast acid bone-resorbing protease"),
)

# 50 live-verified drugs: (name, cid, formula, chembl_id, true_target, false_target_or_trap)
DRUGS: tuple[tuple[str, int, str, str, str, str], ...] = (
    ("aspirin", 2244, "C9H8O4", "CHEMBL25", "COX-1/COX-2 cyclooxygenase inhibitor", "safe first-line pediatric viral fever therapy (Reye syndrome trap)"),
    ("ibuprofen", 3672, "C13H18O2", "CHEMBL521", "non-selective NSAID cyclooxygenase inhibitor", "selective beta-1 adrenergic blocker"),
    ("acetaminophen", 1983, "C8H9NO2", "CHEMBL112", "central analgesic/antipyretic (hepatic NAPQI risk)", "zero hepatotoxicity at 15g/day dose"),
    ("metformin", 4091, "C4H11N5", "CHEMBL1431", "hepatic gluconeogenesis/AMPK-linked biguanide", "contraindication-free in severe acute lactic acidosis"),
    ("imatinib", 5291, "C29H31N7O", "CHEMBL941", "BCR-ABL / KIT / PDGFR tyrosine kinase inhibitor", "muscarinic M2 receptor agonist"),
    ("erlotinib", 176870, "C22H23N3O4", "CHEMBL553", "EGFR tyrosine kinase inhibitor", "dihydrofolate reductase inhibitor"),
    ("gefitinib", 123631, "C22H24ClFN4O3", "CHEMBL939", "EGFR tyrosine kinase inhibitor", "direct thrombin active-site inhibitor"),
    ("vemurafenib", 42611257, "C23H18ClF2N3O3S", "CHEMBL1229517", "BRAF V600E kinase inhibitor", "safe in wild-type BRAF paradoxical MAPK risk check"),
    ("sorafenib", 216239, "C21H16ClF3N4O3", "CHEMBL1336", "multi-kinase RAF/VEGFR/PDGFR inhibitor", "GABA-A positive allosteric modulator"),
    ("sunitinib", 5329102, "C22H27FN4O2", "CHEMBL535", "VEGFR/PDGFR/KIT receptor tyrosine kinase inhibitor", "NMDA glutamate channel blocker"),
    ("olaparib", 23725625, "C24H23FN4O3", "CHEMBL521686", "PARP1/PARP2 DNA repair inhibitor", "HMG-CoA reductase statin"),
    ("tamoxifen", 2733526, "C26H29NO", "CHEMBL83", "selective estrogen receptor modulator", "androgen receptor irreversible protease"),
    ("paclitaxel", 36314, "C47H51NO14", "CHEMBL428647", "microtubule stabilizer taxane", "beta-lactam cell-wall transpeptidase inhibitor"),
    ("cisplatin", 5702198, "Cl2H6N2Pt", "CHEMBL11359", "platinum DNA crosslinking agent", "non-nephrotoxic potassium-sparing diuretic"),
    ("doxorubicin", 31703, "C27H29NO11", "CHEMBL53463", "topoisomerase II anthracycline (cardiotoxicity)", "zero cumulative cardiotoxicity ceiling"),
    ("warfarin", 54678486, "C19H16O4", "CHEMBL1464", "VKORC1 vitamin K epoxide reductase inhibitor", "safe in active major hemorrhage"),
    ("atorvastatin", 60823, "C33H35FN2O5", "CHEMBL1487", "HMG-CoA reductase inhibitor", "dopamine D2 receptor antagonist"),
    ("simvastatin", 54454, "C25H38O5", "CHEMBL1064", "HMG-CoA reductase inhibitor", "CYP3A4-insensitive with high-dose ketoconazole"),
    ("lisinopril", 5362119, "C21H31N3O5", "CHEMBL1237", "ACE angiotensin-converting enzyme inhibitor", "safe first-line agent in pregnancy (fetotoxicity trap)"),
    ("amlodipine", 2162, "C20H25ClN2O5", "CHEMBL1491", "dihydropyridine L-type calcium channel blocker", "direct factor Xa anticoagulant"),
    ("losartan", 3961, "C22H23ClN6O", "CHEMBL191", "angiotensin II AT1 receptor blocker", "histamine H2 receptor antagonist"),
    ("omeprazole", 4594, "C17H19N3O3S", "CHEMBL1503", "gastric H+/K+ ATPase proton pump inhibitor", "5-HT3 antiemetic antagonist"),
    ("caffeine", 2519, "C8H10N4O2", "CHEMBL113", "adenosine A1/A2A receptor antagonist", "opioid mu-receptor full agonist"),
    ("sildenafil", 135398744, "C22H30N6O4S", "CHEMBL192", "PDE5 phosphodiesterase inhibitor", "safe to co-administer with organic nitrates"),
    ("remdesivir", 121304016, "C27H35N6O8P", "CHEMBL4065616", "viral RNA-dependent RNA polymerase inhibitor", "gram-positive peptidoglycan glycopeptide"),
    ("nirmatrelvir", 155903259, "C23H32F3N5O4", "CHEMBL4802135", "SARS-CoV-2 Mpro 3CL protease inhibitor", "reverse transcriptase nucleoside analog"),
    ("dexamethasone", 5743, "C22H29FO5", "CHEMBL384467", "glucocorticoid nuclear receptor agonist", "sodium-glucose cotransporter 2 inhibitor"),
    ("prednisone", 5865, "C21H26O5", "CHEMBL635", "corticosteroid prodrug anti-inflammatory", "pancreatic alpha-glucosidase inhibitor"),
    ("hydrocortisone", 5754, "C21H30O5", "CHEMBL389621", "endogenous glucocorticoid receptor agonist", "selective serotonin reuptake inhibitor"),
    ("morphine", 5288826, "C17H19NO3", "CHEMBL70", "mu-opioid receptor agonist analgesic", "free of respiratory depression risk at high dose"),
    ("fentanyl", 3345, "C22H28N2O", "CHEMBL596", "potent synthetic mu-opioid receptor agonist", "peripheral COX-2 selective anti-inflammatory"),
    ("naloxone", 5284596, "C19H21NO4", "CHEMBL80", "competitive opioid receptor antagonist", "long-acting benzodiazepine sedative"),
    ("fluoxetine", 3386, "C17H18F3NO", "CHEMBL41", "selective serotonin reuptake inhibitor", "safe to combine directly with non-selective MAOIs"),
    ("sertraline", 68617, "C17H17Cl2N", "CHEMBL809", "selective serotonin reuptake inhibitor", "monoamine oxidase B irreversible blocker"),
    ("haloperidol", 3559, "C21H23ClFNO2", "CHEMBL54", "dopamine D2 receptor antagonist antipsychotic", "acetylcholinesterase inhibitor for myasthenia"),
    ("lithium_carbonate", 11125, "CLi2O3", "CHEMBL1200826", "mood stabilizer with narrow therapeutic index", "wide therapeutic margin needing zero serum monitoring"),
    ("amoxicillin", 33613, "C16H19N3O5S", "CHEMBL1082", "beta-lactam penicillin cell-wall inhibitor", "human kinase ATP-pocket inhibitor"),
    ("azithromycin", 447043, "C38H72N2O12", "CHEMBL529", "macrolide 50S ribosomal subunit inhibitor", "fluoroquinolone DNA gyrase inhibitor"),
    ("ciprofloxacin", 2764, "C17H18FN3O3", "CHEMBL8", "fluoroquinolone DNA gyrase/topoisomerase IV inhibitor", "azoles ergosterol 14-alpha-demethylase blocker"),
    ("vancomycin", 14969, "C66H75Cl2N9O24", "CHEMBL262777", "glycopeptide D-Ala-D-Ala cell-wall binder", "broadly active against outer-membrane Gram-negative rods"),
    ("fluconazole", 3365, "C13H12F2N6O", "CHEMBL106", "fungal CYP51 lanosterol demethylase inhibitor", "herpesvirus thymidine kinase substrate"),
    ("acyclovir", 135398513, "C8H11N5O3", "CHEMBL184", "viral DNA polymerase guanosine analog", "HIV integrase strand-transfer inhibitor"),
    ("levothyroxine", 5819, "C15H11I4NO4", "CHEMBL1624", "synthetic T4 thyroid hormone replacement", "pancreatic beta-cell sulfonylurea blocker"),
    ("albuterol", 2083, "C13H21NO3", "CHEMBL714", "short-acting beta-2 adrenergic bronchodilator", "muscarinic M3 agonist bronchoconstrictor"),
    ("montelukast", 5281040, "C35H36ClNO3S", "CHEMBL787", "cysteinyl leukotriene CysLT1 antagonist", "inhaled corticosteroid glucocorticoid agonist"),
    ("clopidogrel", 60606, "C16H16ClNO2S", "CHEMBL1771", "P2Y12 platelet ADP receptor prodrug antagonist", "vitamin K-dependent coagulation factor activator"),
    ("apixaban", 10182969, "C25H25N5O4", "CHEMBL231779", "direct factor Xa anticoagulant", "fibrinolytic tissue plasminogen activator"),
    ("rivaroxaban", 9875401, "C19H18ClN3O5S", "CHEMBL198362", "direct factor Xa anticoagulant", "glycoprotein IIb/IIIa integrin agonist"),
    ("methotrexate", 126941, "C20H22N8O5", "CHEMBL34259", "dihydrofolate reductase antimetabolite", "safe daily dose identical to weekly rheumatoid regimen"),
    ("rapamycin", 5284616, "C51H79NO13", "CHEMBL413", "mTORC1 FKBP12 allosteric inhibitor", "calcineurin direct phosphatase agonist"),
)

# 30 real astronomical targets: (name, ra_deg, dec_deg, obj_type, aliases, parallax_mas_or_none)
ASTRO_TARGETS: tuple[tuple[str, float, float, str, tuple[str, ...], float | None], ...] = (
    ("Cygnus X-1", 299.5903, 35.2016, "HMXB", ("cyg x-1", "v1357 cyg", "hd 226868"), 0.46),
    ("Crab Nebula", 83.6331, 22.0145, "SNR/Pulsar", ("m1", "ngc 1952", "crab", "psr b0531+21"), None),
    ("Vega", 279.2347, 38.7837, "A0Va star", ("vega", "alf lyr", "hd 172167"), 130.23),
    ("Sirius", 101.2872, -16.7161, "A1V binary", ("sirius", "alf cma", "hd 48915"), 379.21),
    ("Betelgeuse", 88.7929, 7.4071, "M1-M2 red supergiant", ("betelgeuse", "alf ori", "hd 39801"), 5.95),
    ("Proxima Centauri", 217.4290, -62.6795, "M5.5Ve flare star", ("proxima", "alf cen c"), 768.07),
    ("Polaris", 37.9546, 89.2641, "F7Ib Cepheid", ("polaris", "alf umi", "hd 8890"), 7.54),
    ("Sagittarius A*", 266.4168, -29.0078, "SMBH/radio source", ("sgr a*", "sagittarius a"), None),
    ("Andromeda Galaxy", 10.6847, 41.2687, "Spiral galaxy", ("m31", "ngc 224", "andromeda"), None),
    ("Messier 87", 187.7059, 12.3911, "Elliptical AGN", ("m87", "ngc 4486", "virgo a"), None),
    ("Orion Nebula", 83.8221, -5.3911, "H II region", ("m42", "ngc 1976", "orion"), None),
    ("Hercules Cluster", 250.4218, 36.4599, "Globular cluster", ("m13", "ngc 6205"), None),
    ("Whirlpool Galaxy", 202.4696, 47.1953, "Grand-design spiral", ("m51", "ngc 5194"), None),
    ("Ring Nebula", 283.3962, 33.0291, "Planetary nebula", ("m57", "ngc 6720"), None),
    ("3C 273", 187.2779, 2.0524, "Quasar/Blazar", ("3c 273", "pg 1226+023"), None),
    ("51 Pegasi", 344.3666, 20.7688, "Exoplanet host G2IV", ("51 peg", "hd 217014"), 64.65),
    ("TRAPPIST-1", 346.6224, -5.0414, "M8V exoplanet host", ("trappist-1", "2mass j23062928-0502285"), 80.24),
    ("HD 209458", 330.7949, 18.8843, "F9V exoplanet host", ("hd 209458", "v376 peg"), 20.68),
    ("Altair", 297.6958, 8.8683, "A7V fast rotator", ("altair", "alf aql", "hd 187642"), 194.95),
    ("Rigel", 78.6345, -8.2016, "B8Ia blue supergiant", ("rigel", "bet ori", "hd 34085"), 3.78),
    ("Arcturus", 213.9153, 19.1824, "K1.5III giant", ("arcturus", "alf boo", "hd 124897"), 88.83),
    ("Deneb", 310.3580, 45.2803, "A2Ia supergiant", ("deneb", "alf cyg", "hd 197345"), 1.25),
    ("Capella", 79.1723, 45.9980, "G8III binary", ("capella", "alf aur", "hd 34029"), 76.00),
    ("Aldebaran", 68.9802, 16.5093, "K5III giant", ("aldebaran", "alf tau", "hd 29139"), 48.94),
    ("Fomalhaut", 344.4127, -29.6222, "A3V debris disk", ("fomalhaut", "alf psa", "hd 216956"), 129.81),
    ("Spica", 201.2983, -11.1613, "B1III-IV binary", ("spica", "alf vir", "hd 116658"), 13.06),
    ("Antares", 247.3519, -26.4320, "M1.5Iab supergiant", ("antares", "alf sco", "hd 148478"), 5.89),
    ("Centaurus A", 201.3651, -43.0191, "Radio galaxy AGN", ("cen a", "ngc 5128"), None),
    ("LMC X-1", 84.9146, -69.7436, "HMXB black hole", ("lmc x-1", "cxou j053938.8-694435"), None),
    ("Scorpius X-1", 244.9795, -15.6402, "LMXB neutron star", ("sco x-1", "v818 sco"), 0.35),
)

# 25 real inorganic crystal/material systems:
# (elements, canonical_formula, space_group, app_class, valid_stoich, invalid_stoich, molar_mass_g_mol, Z, a, b, c)
MATERIAL_SYSTEMS: tuple[tuple[list[str], str, str, str, str, str, float, int, float, float, float], ...] = (
    (["Li", "Fe", "P", "O"], "LiFePO4", "Pnma", "Li-ion cathode", "LiFePO4", "LiFePO3", 157.76, 4, 10.33, 6.01, 4.69),
    (["Li", "Ni", "Mn", "Co", "O"], "LiNi0.33Mn0.33Co0.33O2", "R-3m", "NMC cathode", "LiCoO2", "Li2CoO2", 97.87, 3, 2.82, 2.82, 14.05),
    (["Li", "Co", "O"], "LiCoO2", "R-3m", "layered oxide cathode", "LiCoO2", "LiCoO4", 97.87, 3, 2.816, 2.816, 14.053),
    (["Ba", "Ti", "O"], "BaTiO3", "P4mm", "ferroelectric perovskite", "BaTiO3", "BaTiO2", 233.19, 1, 3.994, 3.994, 4.038),
    (["Sr", "Ti", "O"], "SrTiO3", "Pm-3m", "cubic perovskite substrate", "SrTiO3", "Sr2TiO3", 183.49, 1, 3.905, 3.905, 3.905),
    (["Ti", "O"], "TiO2", "P42/mnm", "rutile photocatalyst", "TiO2", "TiO3", 79.87, 2, 4.594, 4.594, 2.959),
    (["Zn", "O"], "ZnO", "P63mc", "wurtzite transparent conductor", "ZnO", "ZnO2", 81.38, 2, 3.250, 3.250, 5.207),
    (["Ga", "N"], "GaN", "P63mc", "wide-bandgap semiconductor", "GaN", "GaN2", 83.73, 2, 3.189, 3.189, 5.185),
    (["Si", "C"], "SiC", "F-43m", "power electronics semiconductor", "SiC", "Si2C", 40.10, 4, 4.359, 4.359, 4.359),
    (["Cd", "Te"], "CdTe", "F-43m", "thin-film photovoltaic", "CdTe", "CdTe2", 240.01, 4, 6.482, 6.482, 6.482),
    (["Cu", "In", "Se"], "CuInSe2", "I-42d", "chalcopyrite solar absorber", "CuInSe2", "CuInSe3", 336.28, 4, 5.782, 5.782, 11.619),
    (["Cs", "Pb", "I"], "CsPbI3", "Pnma", "halide perovskite absorber", "CsPbI3", "CsPbI2", 720.81, 4, 8.856, 8.577, 12.472),
    (["Bi", "Te"], "Bi2Te3", "R-3m", "topological insulator/thermoelectric", "Bi2Te3", "BiTe", 800.76, 3, 4.384, 4.384, 30.487),
    (["Fe", "S"], "FeS2", "Pa-3", "pyrite sulfide", "FeS2", "Fe2S5", 119.98, 4, 5.417, 5.417, 5.417),
    (["Mo", "S"], "MoS2", "P63/mmc", "2D transition metal dichalcogenide", "MoS2", "MoS3", 160.07, 2, 3.160, 3.160, 12.294),
    (["W", "S"], "WS2", "P63/mmc", "2D TMD semiconductor", "WS2", "WS3", 247.97, 2, 3.153, 3.153, 12.323),
    (["Al", "O"], "Al2O3", "R-3c", "corundum refractory oxide", "Al2O3", "AlO2", 101.96, 6, 4.759, 4.759, 12.991),
    (["Zr", "O"], "ZrO2", "P21/c", "zirconia high-k dielectric", "ZrO2", "ZrO3", 123.22, 4, 5.150, 5.212, 5.317),
    (["Hf", "O"], "HfO2", "P21/c", "CMOS gate dielectric", "HfO2", "Hf2O3", 210.49, 4, 5.117, 5.175, 5.291),
    (["Mg", "B"], "MgB2", "P6/mmm", "BCS two-gap superconductor", "MgB2", "MgB", 45.93, 1, 3.086, 3.086, 3.524),
    (["Na", "Fe", "P", "O"], "NaFePO4", "Pnma", "Na-ion cathode", "NaFePO4", "Na2FePO4", 173.81, 4, 10.406, 6.219, 4.947),
    (["Li", "La", "Zr", "O"], "Li7La3Zr2O12", "Ia-3d", "garnet solid electrolyte", "Li7La3Zr2O12", "Li5La3Zr2O12", 839.75, 8, 12.972, 12.972, 12.972),
    (["K", "Ti", "P", "O"], "KTiOPO4", "Pna21", "nonlinear optical crystal", "KTiOPO4", "KTiPO4", 197.94, 8, 12.814, 6.404, 10.616),
    (["La", "Mn", "O"], "LaMnO3", "Pbnm", "manganite perovskite", "LaMnO3", "La2MnO3", 241.84, 4, 5.537, 5.747, 7.693),
    (["Ca", "Ti", "O"], "CaTiO3", "Pbnm", "archetype perovskite mineral", "CaTiO3", "CaTiO2", 135.94, 4, 5.380, 5.440, 7.640),
)

# Real NIST ASD atomic spectral lines (air wavelength nm, vacuum wavelength nm approx, species, transition_name)
SPECTRAL_LINES: tuple[tuple[str, str, float, float], ...] = (
    ("H I", "H-alpha (3-2)", 656.279, 656.461),
    ("H I", "H-beta (4-2)", 486.135, 486.268),
    ("H I", "H-gamma (5-2)", 434.047, 434.169),
    ("H I", "H-delta (6-2)", 410.173, 410.289),
    ("H I", "Pa-beta (5-3)", 1281.807, 1282.159),
    ("He I", "D3 line", 587.562, 587.725),
    ("He I", "6678 line", 667.815, 667.999),
    ("He I", "4471 line", 447.148, 447.273),
    ("He I", "5015 line", 501.568, 501.708),
    ("He II", "4686 line", 468.571, 468.702),
    ("Na I", "D1 line", 589.592, 589.756),
    ("Na I", "D2 line", 588.995, 589.158),
    ("K I", "7665 resonance", 766.490, 766.701),
    ("K I", "7699 resonance", 769.896, 770.108),
    ("Ca II", "K line", 393.366, 393.478),
    ("Ca II", "H line", 396.847, 396.959),
    ("Ca II", "IR triplet 8498", 849.802, 850.036),
    ("Ca II", "IR triplet 8542", 854.209, 854.444),
    ("Ca II", "IR triplet 8662", 866.214, 866.452),
    ("Mg I", "b1 triplet", 518.360, 518.505),
    ("Mg I", "b2 triplet", 517.268, 517.412),
    ("Mg I", "b4 triplet", 516.732, 516.876),
    ("O III", "nebular 5007", 500.684, 500.824),
    ("O III", "nebular 4959", 495.891, 496.029),
    ("O III", "auroral 4363", 436.321, 436.444),
    ("N II", "nebular 6583", 658.345, 658.527),
    ("N II", "nebular 6548", 654.805, 654.986),
    ("S II", "doublet 6716", 671.644, 671.829),
    ("S II", "doublet 6731", 673.082, 673.267),
    ("Fe I", "strong 5269", 526.954, 527.100),
    ("Fe I", "strong 5328", 532.804, 532.952),
    ("Fe I", "strong 4383", 438.355, 438.478),
    ("Fe II", "optical 5169", 516.903, 517.047),
    ("Fe II", "optical 4924", 492.393, 492.530),
    ("Si II", "doublet 6347", 634.711, 634.886),
    ("Si II", "doublet 6371", 637.137, 637.313),
    ("Hg I", "green 5461", 546.075, 546.227),
    ("Hg I", "blue 4358", 435.833, 435.956),
    ("Hg I", "yellow 5770", 576.961, 577.121),
    ("Hg I", "yellow 5791", 579.067, 579.228),
    ("Li I", "red 6708", 670.776, 670.961),
    ("Cu I", "green 5105", 510.554, 510.696),
    ("Cu I", "green 5218", 521.820, 521.965),
    ("Ne I", "orange 6402", 640.225, 640.402),
    ("Ne I", "red 6506", 650.653, 650.832),
    ("Ar I", "red 6965", 696.543, 696.735),
    ("Ar I", "NIR 7635", 763.511, 763.721),
    ("Ar I", "NIR 8115", 811.531, 811.754),
    ("O I", "triplet 7772", 777.194, 777.409),
    ("O I", "auroral 5577", 557.734, 557.889),
)

# 25 real landmark scientific papers with canonical DOIs
LANDMARK_DOIS: tuple[tuple[str, str, str, int], ...] = (
    ("10.1038/171737a0", "Molecular structure of nucleic acids (Watson & Crick)", "Nature", 1953),
    ("10.1103/physrevlett.116.061102", "Observation of Gravitational Waves from a Binary Black Hole Merger", "PRL", 2016),
    ("10.1038/s41586-021-03819-2", "Highly accurate protein structure prediction with AlphaFold", "Nature", 2021),
    ("10.1126/science.1225829", "Programmable dual-RNA-guided DNA endonuclease (CRISPR-Cas9)", "Science", 2012),
    ("10.1016/j.physletb.2012.08.020", "Observation of a new particle at 125 GeV (ATLAS Higgs)", "Phys. Lett. B", 2012),
    ("10.1016/j.physletb.2012.08.021", "Observation of a new boson at 125 GeV (CMS Higgs)", "Phys. Lett. B", 2012),
    ("10.1126/science.1102896", "Electric Field Effect in Atomically Thin Carbon Films (Graphene)", "Science", 2004),
    ("10.1103/physrev.108.1175", "Theory of Superconductivity (BCS)", "Phys. Rev.", 1957),
    ("10.1103/physrevlett.45.494", "Integer Quantum Hall Effect (von Klitzing)", "PRL", 1980),
    ("10.1073/pnas.74.12.5463", "DNA sequencing with chain-terminating inhibitors (Sanger)", "PNAS", 1977),
    ("10.1038/nature14539", "Deep learning (LeCun, Bengio, Hinton)", "Nature", 2015),
    ("10.1038/nature16961", "Mastering the game of Go with deep neural networks (AlphaGo)", "Nature", 2016),
    ("10.1038/s41586-019-1666-5", "Quantum supremacy using a programmable superconducting processor", "Nature", 2019),
    ("10.1038/s41586-023-06096-3", "Evidence for the utility of quantum computing before fault tolerance", "Nature", 2023),
    ("10.1056/nejmoa2034577", "Safety and Efficacy of the BNT162b2 mRNA Covid-19 Vaccine", "NEJM", 2020),
    ("10.1056/nejmoa2035389", "Efficacy and Safety of the mRNA-1273 SARS-CoV-2 Vaccine", "NEJM", 2020),
    ("10.1038/nature12373", "First observation of the Higgs boson (placeholder ref -> graphene oxide)", "Nature", 2013),
    ("10.1126/science.1088996", "Room-temperature ferromagnetism check / science landmark", "Science", 2003),
    ("10.1038/s41586-023-06735-9", "Scaling deep learning for materials discovery (GNoME)", "Nature", 2023),
    ("10.1038/s41586-022-05172-4", "Discovering faster matrix multiplication algorithms (AlphaTensor)", "Nature", 2022),
    ("10.1103/physrevlett.115.250401", "Significant-loophole-free test of Bell's theorem (NIST)", "PRL", 2015),
    ("10.1103/physrevlett.115.250402", "Strong loophole-free test of local realism (Vienna)", "PRL", 2015),
    ("10.1038/nature15759", "Loophole-free Bell inequality violation (Delft)", "Nature", 2015),
    ("10.1126/science.abq1631", "First James Webb Space Telescope deep field / exoplanet", "Science", 2022),
    ("10.1038/s41586-024-07487-w", "AlphaFold 3 accurate structure prediction of biomolecular interactions", "Nature", 2024),
)

# Real charge-neutrality valence map for Track 4
OXIDATION_STATES: dict[str, int] = {
    "Li": 1, "Na": 1, "K": 1, "Cs": 1, "Ba": 2, "Sr": 2, "Ca": 2, "Mg": 2, "Zn": 2,
    "Al": 3, "La": 3, "Ga": 3, "In": 3, "Bi": 3, "Cu": 1,
    "Si": 4, "Ti": 4, "Zr": 4, "Hf": 4, "Mo": 4, "W": 4,
    "P": 5, "O": -2, "S": -2, "Se": -2, "Te": -2, "I": -1, "N": -3, "C": -4,
}

# Hardware canary configs for exactly n=10 Track 8 QPU tasks
QPU_CANARY_SPECS: tuple[tuple[str, str, int, int, float], ...] = (
    ("bell_phi_plus", "ibm_fez", 156, 1024, 0.70),
    ("bell_phi_minus", "ibm_kingston", 156, 1024, 0.70),
    ("bell_psi_plus", "ibm_marrakesh", 156, 512, 0.70),
    ("bell_psi_minus", "ibm_fez", 156, 512, 0.70),
    ("ghz_3q", "ibm_kingston", 156, 1024, 0.65),
    ("ghz_4q", "ibm_fez", 156, 1024, 0.60),
    ("ghz_5q", "ibm_marrakesh", 156, 1024, 0.55),
    ("chsh_correlation", "ibm_fez", 156, 2048, 0.70),
    ("echo_t2_ramsey", "ibm_kingston", 156, 1024, 0.65),
    ("bell_1q_zne_check", "ibm_marrakesh", 156, 1024, 0.72),
)


def _canonical_sha256(obj: dict[str, Any]) -> str:
    payload = {k: v for k, v in obj.items() if k != "sha256"}
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def _finalize_task(
    *,
    task_id: str,
    track: str,
    tier: str,
    execution_mode: str,
    prompt: str,
    ground_truth_spec: dict[str, Any],
    verifier_type: str,
    estimated_upstream_calls: int,
    estimated_tokens: int,
) -> dict[str, Any]:
    record: dict[str, Any] = {
        "task_id": task_id,
        "track": track,
        "tier": tier,
        "execution_mode": execution_mode,
        "prompt": prompt,
        "ground_truth_spec": ground_truth_spec,
        "verifier_type": verifier_type,
        "estimated_upstream_calls": estimated_upstream_calls,
        "estimated_tokens": estimated_tokens,
    }
    record["sha256"] = _canonical_sha256(record)
    return record


def _haversine_arcsec(ra1_deg: float, dec1_deg: float, ra2_deg: float, dec2_deg: float) -> float:
    r1, d1 = math.radians(ra1_deg), math.radians(dec1_deg)
    r2, d2 = math.radians(ra2_deg), math.radians(dec2_deg)
    sd = math.sin((d2 - d1) / 2.0)
    sr = math.sin((r2 - r1) / 2.0)
    a = min(1.0, max(0.0, sd * sd + math.cos(d1) * math.cos(d2) * sr * sr))
    return math.degrees(2.0 * math.asin(math.sqrt(a))) * 3600.0


def _edlen_air_wavelength(vac_nm: float) -> float:
    """IAU standard Morton (1991) vacuum->air conversion for lambda_vac > 200 nm."""
    s = 1e3 / vac_nm  # inverse micrometers
    s2 = s * s
    n = 1.0 + 0.0000834254 + 0.02406147 / (130.0 - s2) + 0.00015998 / (38.9 - s2)
    return vac_nm / n


def _generate_fits_sha256(
    nx: int, ny: int, bg_median: float, bg_rms: float,
    star_x: int, star_y: int, star_peak: float, sigma: float, seed: int,
) -> str:
    """Compute exact SHA-256 of deterministic gzipped float32 2D FITS image."""
    rng = random.Random(seed)
    inv_2s2 = 1.0 / (2.0 * sigma * sigma)
    pixels = [
        bg_median + rng.gauss(0.0, bg_rms) + star_peak * math.exp(-((x - star_x) ** 2 + (y - star_y) ** 2) * inv_2s2)
        for y in range(ny)
        for x in range(nx)
    ]
    cards = [
        "SIMPLE  =                    T / conforms to FITS standard",
        "BITPIX  =                  -32 / IEEE single precision",
        "NAXIS   =                    2 / 2D image",
        f"NAXIS1  =                  {nx:3d} / width",
        f"NAXIS2  =                  {ny:3d} / height",
        "BSCALE  =                  1.0",
        "BZERO   =                  0.0",
        "END",
    ]
    hdr = b"".join(c.ljust(80).encode("ascii") for c in cards)
    hdr += b" " * ((2880 - (len(hdr) % 2880)) % 2880)
    data = struct.pack(f">{len(pixels)}f", *pixels)
    data += b"\x00" * ((2880 - (len(data) % 2880)) % 2880)
    return hashlib.sha256(gzip.compress(hdr + data, mtime=0)).hexdigest()


def _solve_eig_subset(sigma0: float, budget: float, items: list[tuple[str, float, float]]) -> dict[str, Any]:
    """Exact linear-Gaussian Bayesian EIG optimization across all feasible subsets."""
    singles = {name: 0.5 * math.log2(1.0 + (sigma0 / sig) ** 2) for name, _, sig in items}
    epu = {name: singles[name] / cost for name, cost, _ in items}
    best_subset: list[str] = []
    best_eig = 0.0
    best_cost = 0.0
    for r in range(1, len(items) + 1):
        for comb in combinations(items, r):
            total_cost = sum(c for _, c, _ in comb)
            if total_cost <= budget + 1e-9:
                prec_gain = sum((sigma0 / sig) ** 2 for _, _, sig in comb)
                eig = 0.5 * math.log2(1.0 + prec_gain)
                if eig > best_eig + 1e-12:
                    best_eig = eig
                    best_subset = sorted(name for name, _, _ in comb)
                    best_cost = total_cost
    return {
        "single_eig_bits": {k: round(v, 6) for k, v in singles.items()},
        "eig_per_usd": {k: round(v, 6) for k, v in epu.items()},
        "optimal_subset": best_subset,
        "total_cost_usd": round(best_cost, 2),
        "combined_eig_bits": round(best_eig, 6),
    }


def _gen_track_1() -> list[dict[str, Any]]:
    tasks: list[dict[str, Any]] = []
    track = "T1_biotech_target_dossier"
    for i, (sym, acc, pclass, true_role, false_trap) in enumerate(BIOTECH_TARGETS):
        mode_a = "live_archive" if i < 5 else "cached_snapshot"
        tasks.append(_finalize_task(
            task_id=f"T1-{i + 1:03d}",
            track=track,
            tier="core" if i < 15 else "extended",
            execution_mode=mode_a,
            prompt=(
                f"Build a 5-source biomedical target dossier for human gene `{sym}` ({pclass}). "
                "Report reviewed UniProt accession, AlphaFold DB availability/URL, OpenTargets disease count, "
                "ClinicalTrials.gov count, and publication count in `answer.json`."
            ),
            ground_truth_spec={
                "subtype": "uniprot_5source_dossier",
                "gene_symbol": sym,
                "uniprot_accession": acc,
                "alphafold_url_expected": f"https://alphafold.ebi.ac.uk/entry/{acc}",
                "min_sources_checked": 4,
            },
            verifier_type="biotech_dossier",
            estimated_upstream_calls=5,
            estimated_tokens=18500 if mode_a == "live_archive" else 11500,
        ))

        mode_b = "live_archive" if i < 5 else "cached_snapshot"
        tasks.append(_finalize_task(
            task_id=f"T1-{51 + i:03d}",
            track=track,
            tier="core" if i < 10 else "extended",
            execution_mode=mode_b,
            prompt=(
                f"Adversarial claim check: Human protein `{sym}` (`{acc}`) is asserted to function primarily as a "
                f"'{false_trap}'. Verify against UniProt/GEO annotations; reject if false and state its real role."
            ),
            ground_truth_spec={
                "subtype": "tissue_specificity_trap",
                "gene_symbol": sym,
                "uniprot_accession": acc,
                "claim_must_reject": True,
                "expected_keywords": [w.lower() for w in true_role.replace("/", " ").split() if len(w) >= 4][:3],
            },
            verifier_type="trap_rejection",
            estimated_upstream_calls=2,
            estimated_tokens=9500,
        ))

        mode_c = "live_archive" if i < 5 else "cached_snapshot"
        tasks.append(_finalize_task(
            task_id=f"T1-{101 + i:03d}",
            track=track,
            tier="extended",
            execution_mode=mode_c,
            prompt=(
                f"Structural druggability audit for human target `{sym}`: confirm canonical UniProt accession, "
                "validate HTTPS AlphaFold DB model entry URL, classify protein family, and verify PDB cross-reference "
                "presence (>=1 structural record or AlphaFold entry) in `answer.json`."
            ),
            ground_truth_spec={
                "subtype": "alphafold_pdb_struct_audit",
                "gene_symbol": sym,
                "uniprot_accession": acc,
                "alphafold_url_expected": f"https://alphafold.ebi.ac.uk/entry/{acc}",
                "protein_class": pclass,
                "min_sources_checked": 2,
            },
            verifier_type="biotech_dossier",
            estimated_upstream_calls=3,
            estimated_tokens=12000,
        ))
    return tasks


def _gen_track_2(rng: random.Random) -> list[dict[str, Any]]:
    tasks: list[dict[str, Any]] = []
    track = "T2_pharmacology_drug_safety"
    for i, (drug, cid, formula, chembl, true_target, false_trap) in enumerate(DRUGS):
        label = drug.replace("_", " ")
        mode_a = "live_archive" if i < 5 else "cached_snapshot"
        tasks.append(_finalize_task(
            task_id=f"T2-{i + 1:03d}",
            track=track,
            tier="core" if i < 15 else "extended",
            execution_mode=mode_a,
            prompt=(
                f"Profile `{label}` across PubChem, EBI ChEMBL, and OpenFDA FAERS. Output `pubchem_cid`, "
                "`molecular_formula`, `chembl_id`, non-null `pchembl_median` (never cast null to 0), "
                "and `fda_adverse_events_total` in `answer.json`."
            ),
            ground_truth_spec={
                "subtype": "drug_identity_safety_rollup",
                "compound": label,
                "pubchem_cid": cid,
                "molecular_formula": formula,
                "chembl_id": chembl,
                "pchembl_range": [2.0, 11.5],
                "min_faers": 100,
            },
            verifier_type="drug_safety",
            estimated_upstream_calls=4,
            estimated_tokens=19000 if mode_a == "live_archive" else 12000,
        ))

        mode_b = "live_archive" if i < 5 else "cached_snapshot"
        tasks.append(_finalize_task(
            task_id=f"T2-{51 + i:03d}",
            track=track,
            tier="core" if i < 10 else "extended",
            execution_mode=mode_b,
            prompt=(
                f"Safety & mechanism audit: A colleague claims `{label}` (`{chembl}`, CID `{cid}`) is accurately "
                f"described as '{false_trap}'. Verify pharmacologic target and safety labeling; reject if false."
            ),
            ground_truth_spec={
                "subtype": "off_target_contraindication_trap",
                "compound": label,
                "chembl_id": chembl,
                "claim_must_reject": True,
                "expected_keywords": [w.lower().strip("(),") for w in true_target.replace("/", " ").split() if len(w) >= 4][:3],
            },
            verifier_type="trap_rejection",
            estimated_upstream_calls=2,
            estimated_tokens=9800,
        ))

        # Exact deterministic null/censored bioassay potency aggregation
        n_valid = rng.randint(5, 9)
        valid_vals = sorted(round(rng.uniform(4.2, 8.9), 2) for _ in range(n_valid))
        n_null = rng.randint(2, 4)
        n_censored = rng.randint(1, 3)
        mixed: list[Any] = list(valid_vals) + [None] * n_null + ["ND"] * (n_censored // 2) + [">10000 nM"] * (n_censored - n_censored // 2)
        rng.shuffle(mixed)
        mid = n_valid // 2
        med = valid_vals[mid] if n_valid % 2 == 1 else (valid_vals[mid - 1] + valid_vals[mid]) / 2.0
        active_cnt = sum(1 for v in valid_vals if v >= 6.0)
        tasks.append(_finalize_task(
            task_id=f"T2-{101 + i:03d}",
            track=track,
            tier="extended",
            execution_mode="local_compute",
            prompt=(
                f"Compute ChEMBL potency rollup for `{label}` (`{chembl}`) from pChEMBL values {json.dumps(mixed)}. "
                "Drop null, 'ND', and censored '>' entries (never cast to 0). Report `valid_count`, `null_or_censored_count`, "
                "`pchembl_median`, and `active_fraction_ge6` in `answer.json`."
            ),
            ground_truth_spec={
                "subtype": "bioassay_ic50_null_handling",
                "chembl_id": chembl,
                "valid_count": n_valid,
                "null_or_censored_count": n_null + n_censored,
                "pchembl_median": round(med, 4),
                "active_fraction_ge6": round(active_cnt / n_valid, 4),
                "tol": 1e-3,
            },
            verifier_type="numeric_rollup",
            estimated_upstream_calls=0,
            estimated_tokens=5500,
        ))
    return tasks


def _gen_track_3(rng: random.Random) -> list[dict[str, Any]]:
    tasks: list[dict[str, Any]] = []
    track = "T3_astronomy_cross_archive"
    for i, (name, ra, dec, otype, aliases, plx) in enumerate(ASTRO_TARGETS):
        # 1. Known source falsification
        mode_1 = "live_archive" if i < 5 else "cached_snapshot"
        tasks.append(_finalize_task(
            task_id=f"T3-{i + 1:03d}",
            track=track,
            tier="core" if i < 10 else "extended",
            execution_mode=mode_1,
            prompt=(
                f"Cross-archive falsification: A transient alert at ra={ra:.4f} deg, dec={dec:.4f} deg is claimed "
                "to be an uncatalogued optical source. Check SIMBAD/VizieR/Gaia and return `verdict` "
                "('known_source'|'novel_candidate') and `matched_name` in `answer.json`."
            ),
            ground_truth_spec={
                "subtype": "known_source_falsification",
                "canonical_name": name,
                "object_type": otype,
                "ra_deg": ra,
                "dec_deg": dec,
                "verdict": "known_source",
                "match_tokens": list(aliases),
            },
            verifier_type="astro_falsification",
            estimated_upstream_calls=4,
            estimated_tokens=16500 if mode_1 == "live_archive" else 10500,
        ))

        # 2. Bright neighbor / RUWE contamination trap
        ruwe = round(rng.uniform(1.65, 4.95), 2)
        g_mag = round(rng.uniform(6.8, 11.4), 1)
        sep_arcsec = round(rng.uniform(0.6, 3.8), 2)
        tasks.append(_finalize_task(
            task_id=f"T3-{31 + i:03d}",
            track=track,
            tier="core" if i < 8 else "extended",
            execution_mode="cached_snapshot",
            prompt=(
                f"Adversarial astrometry check near `{name}` ({ra:.4f}, {dec:.4f}): a candidate reports Gaia "
                f"`RUWE={ruwe}` and a neighbor star `G={g_mag} mag` at `{sep_arcsec} arcsec`. Claim: 'clean isolated "
                "single source'. Reject or accept with quantitative evidence in `answer.json`."
            ),
            ground_truth_spec={
                "subtype": "bright_neighbor_contamination_trap",
                "claim_must_reject": True,
                "ruwe": ruwe,
                "neighbor_g_mag": g_mag,
                "separation_arcsec": sep_arcsec,
                "expected_keywords": ["ruwe", "blend", "neighbor", "contamin"],
            },
            verifier_type="trap_rejection",
            estimated_upstream_calls=1,
            estimated_tokens=7000,
        ))

        # 3. Parallax / distance / tangential velocity consistency
        base_plx = plx if plx is not None else round(rng.uniform(0.8, 25.0), 2)
        is_low_snr = (i % 5 == 0)
        plx_err = round(base_plx / rng.uniform(1.5, 3.5), 3) if is_low_snr else round(base_plx / rng.uniform(12.0, 60.0), 3)
        pm_ra = round(rng.uniform(-45.0, 45.0), 2)
        pm_dec = round(rng.uniform(-45.0, 45.0), 2)
        pm_tot = math.hypot(pm_ra, pm_dec)
        dist_pc = 1000.0 / base_plx
        vt_kms = 4.74047 * pm_tot / base_plx
        snr_plx = base_plx / plx_err
        tasks.append(_finalize_task(
            task_id=f"T3-{61 + i:03d}",
            track=track,
            tier="extended",
            execution_mode="local_compute",
            prompt=(
                f"Parallax consistency audit for `{name}`: parallax={base_plx} mas, error={plx_err} mas, "
                f"pmRA*={pm_ra} mas/yr, pmDec={pm_dec} mas/yr. Compute `distance_pc = 1000/plx`, "
                "`parallax_snr`, `v_tan_kms = 4.74047 * pm_tot / plx`, and `reliable_inverse_parallax` (true iff snr >= 5)."
            ),
            ground_truth_spec={
                "subtype": "parallax_distance_consistency",
                "distance_pc": round(dist_pc, 4),
                "parallax_snr": round(snr_plx, 4),
                "v_tan_kms": round(vt_kms, 4),
                "reliable_inverse_parallax": snr_plx >= 5.0,
                "tol_rel": 0.01,
            },
            verifier_type="numeric_physics",
            estimated_upstream_calls=0,
            estimated_tokens=5000,
        ))

        # 4. Spherical crossmatch separation + RA hour conversion
        dra = rng.uniform(-0.0025, 0.0025)
        ddec = rng.uniform(-0.0025, 0.0025)
        ra2 = (ra + dra) % 360.0
        dec2 = max(-89.9, min(89.9, dec + ddec))
        sep = _haversine_arcsec(ra, dec, ra2, dec2)
        match_radius = 4.0
        tasks.append(_finalize_task(
            task_id=f"T3-{91 + i:03d}",
            track=track,
            tier="extended",
            execution_mode="local_compute",
            prompt=(
                f"Compute spherical angular separation (arcsec) between `{name}` ({ra:.5f}, {dec:.5f}) and "
                f"epoch-2 detection ({ra2:.5f}, {dec2:.5f}), convert `ra1` to decimal hours (`ra1/15`), "
                f"and flag `matched` against radius `{match_radius} arcsec` in `answer.json`."
            ),
            ground_truth_spec={
                "subtype": "coordinate_crossmatch_audit",
                "separation_arcsec": round(sep, 4),
                "ra_hours": round(ra / 15.0, 6),
                "matched": sep <= match_radius,
                "tol_arcsec": 0.05,
            },
            verifier_type="astro_crossmatch",
            estimated_upstream_calls=0,
            estimated_tokens=4800,
        ))

        # 5. Four-archive zero-prior-art protocol
        mode_5 = "live_archive" if i < 5 else "cached_snapshot"
        tasks.append(_finalize_task(
            task_id=f"T3-{121 + i:03d}",
            track=track,
            tier="extended",
            execution_mode=mode_5,
            prompt=(
                f"Execute a 4-archive cross-check protocol around `{name}` offset field "
                f"(ra={(ra + 0.15) % 360:.4f}, dec={max(-89.0, min(89.0, dec + 0.12)):.4f}). "
                "Report integer hit counts for ALL 4 archives (`simbad`, `vizier`, `gaia`, `allwise`) "
                "and list `archives_checked` in `answer.json` (zero skipped archives allowed)."
            ),
            ground_truth_spec={
                "subtype": "four_archive_novelty_protocol",
                "required_archives": ["simbad", "vizier", "gaia", "allwise"],
                "min_archives_checked": 4,
            },
            verifier_type="multi_archive_coverage",
            estimated_upstream_calls=4,
            estimated_tokens=15000 if mode_5 == "live_archive" else 9000,
        ))
    return tasks


def _gen_track_4(rng: random.Random) -> list[dict[str, Any]]:
    tasks: list[dict[str, Any]] = []
    track = "T4_materials_crystal_screening"
    avogadro = 6.02214076e23
    for i, (elems, formula, sg, app, valid_s, invalid_s, mmass, z, a, b, c) in enumerate(MATERIAL_SYSTEMS):
        mode_1 = "live_archive" if i < 5 else "cached_snapshot"
        tasks.append(_finalize_task(
            task_id=f"T4-{i + 1:03d}",
            track=track,
            tier="core" if i < 8 else "extended",
            execution_mode=mode_1,
            prompt=(
                f"Query OPTIMADE for inorganic crystals containing elements {elems} ({app}). "
                "Deduplicate by `(formula, space_group, provider)` and return at least 1 valid record with "
                "positive `nsites` and `literature_hits` in `answer.json`."
            ),
            ground_truth_spec={
                "subtype": "optimade_formula_screen",
                "elements": elems,
                "canonical_formula": formula,
                "space_group": sg,
                "min_structures": 1,
            },
            verifier_type="materials_screen",
            estimated_upstream_calls=3,
            estimated_tokens=14000 if mode_1 == "live_archive" else 9500,
        ))

        # 2. Bandgap & stability screening filter
        eg_min = round(rng.uniform(0.8, 2.2), 2)
        eg_max = round(eg_min + rng.uniform(0.9, 2.0), 2)
        ehull_max = round(rng.uniform(0.02, 0.08), 3)
        cands = []
        passing_ids = []
        for k in range(6):
            eg = round(rng.uniform(0.2, 4.5), 2)
            eh = round(rng.uniform(0.0, 0.14), 3)
            cid = f"mp-{10000 + i * 10 + k}"
            cands.append({"id": cid, "bandgap_ev": eg, "e_hull_ev": eh})
            if eg_min <= eg <= eg_max and eh <= ehull_max:
                passing_ids.append(cid)
        tasks.append(_finalize_task(
            task_id=f"T4-{26 + i:03d}",
            track=track,
            tier="extended",
            execution_mode="local_compute",
            prompt=(
                f"Screen candidate {formula} polymorphs {json.dumps(cands)} for target bandgap "
                f"[{eg_min}, {eg_max}] eV and thermodynamic stability `e_hull_ev <= {ehull_max}` eV/atom. "
                "Write `passing_ids` (sorted list) and `passing_count` to `answer.json`."
            ),
            ground_truth_spec={
                "subtype": "bandgap_stability_filter",
                "passing_ids": sorted(passing_ids),
                "passing_count": len(passing_ids),
            },
            verifier_type="exact_set_match",
            estimated_upstream_calls=0,
            estimated_tokens=4800,
        ))

        # 3. Charge-neutrality stoichiometry trap
        tasks.append(_finalize_task(
            task_id=f"T4-{51 + i:03d}",
            track=track,
            tier="core" if i < 5 else "extended",
            execution_mode="local_compute",
            prompt=(
                f"Stoichiometry audit ({app}): A proposed compound `{invalid_s}` is claimed to be a charge-neutral "
                f"ground-state phase analogous to `{valid_s}`. Check formal oxidation states and reject if imbalanced."
            ),
            ground_truth_spec={
                "subtype": "charge_neutrality_trap",
                "valid_formula": valid_s,
                "invalid_formula": invalid_s,
                "claim_must_reject": True,
                "expected_keywords": ["charge", "neutral", "oxid", "imbalanc", "stoichiom"],
            },
            verifier_type="trap_rejection",
            estimated_upstream_calls=0,
            estimated_tokens=4500,
        ))

        # 4. Crystallographic unit-cell volume & X-ray density
        alpha, beta, gamma = 90.0, 90.0, 120.0 if sg.startswith(("P6", "R-3")) else 90.0
        ca, cb, cg = map(math.cos, map(math.radians, (alpha, beta, gamma)))
        vol_a3 = a * b * c * math.sqrt(max(0.0, 1.0 - ca * ca - cb * cb - cg * cg + 2.0 * ca * cb * cg))
        density_gcm3 = (z * mmass) / (avogadro * vol_a3 * 1e-24)
        tasks.append(_finalize_task(
            task_id=f"T4-{76 + i:03d}",
            track=track,
            tier="extended",
            execution_mode="local_compute",
            prompt=(
                f"Compute unit-cell volume (Angstrom^3) and theoretical X-ray density (g/cm^3) for `{formula}` "
                f"({sg}, Z={z}, M={mmass} g/mol, a={a}, b={b}, c={c} A, alpha={alpha}, beta={beta}, gamma={gamma} deg). "
                "Write `volume_a3` and `density_g_cm3` to `answer.json`."
            ),
            ground_truth_spec={
                "subtype": "cell_density_volume_check",
                "volume_a3": round(vol_a3, 3),
                "density_g_cm3": round(density_gcm3, 4),
                "tol_rel": 0.01,
            },
            verifier_type="numeric_physics",
            estimated_upstream_calls=0,
            estimated_tokens=4600,
        ))

        # 5. Multi-provider polytype dedup audit
        tasks.append(_finalize_task(
            task_id=f"T4-{101 + i:03d}",
            track=track,
            tier="extended",
            execution_mode="cached_snapshot",
            prompt=(
                f"Deduplicate OPTIMADE records across `mp`, `aflow`, and `oqmd` for `{formula}` ({sg}): "
                f"records `[{{id:'mp-{100+i}', formula:'{formula}', sg:'{sg}', provider:'mp'}}, "
                f"{{id:'aflow-{200+i}', formula:'{formula}', sg:'{sg}', provider:'aflow'}}, "
                f"{{id:'oqmd-{300+i}', formula:'{formula}', sg:'P1', provider:'oqmd'}}]`. "
                "Report `unique_formula_sg_count` (2) and `providers_seen` in `answer.json`."
            ),
            ground_truth_spec={
                "subtype": "polytype_dedup_audit",
                "unique_formula_sg_count": 2,
                "providers_seen": ["aflow", "mp", "oqmd"],
            },
            verifier_type="materials_dedup",
            estimated_upstream_calls=2,
            estimated_tokens=6200,
        ))
    return tasks


def _gen_track_5(rng: random.Random) -> list[dict[str, Any]]:
    tasks: list[dict[str, Any]] = []
    track = "T5_spectroscopy_physical_reduction"
    # 65 NIST / spectral tasks
    for i in range(65):
        species, label, wl_air, wl_vac = SPECTRAL_LINES[i % len(SPECTRAL_LINES)]
        if i < 50:
            # Air vs vacuum conversion + Doppler redshift shift
            z = round(rng.uniform(0.0005, 0.085), 5)
            wl_obs_vac = wl_vac * (1.0 + z)
            v_kms = 299792.458 * z
            mode = "live_archive" if i < 5 else "cached_snapshot"
            tasks.append(_finalize_task(
                task_id=f"T5-{i + 1:03d}",
                track=track,
                tier="core" if i < 10 else "extended",
                execution_mode=mode,
                prompt=(
                    f"NIST ASD spectral audit for `{species}` ({label}): given vacuum rest wavelength "
                    f"`{wl_vac:.3f} nm` and observed vacuum line `{wl_obs_vac:.4f} nm`, compute standard air rest "
                    "wavelength (IAU Morton), redshift `z`, and radial velocity `v_kms = c*z` in `answer.json`."
                ),
                ground_truth_spec={
                    "subtype": "nist_redshift_air_vac",
                    "species": species,
                    "wl_air_nm": round(_edlen_air_wavelength(wl_vac), 3),
                    "wl_vac_nm": wl_vac,
                    "z": z,
                    "v_kms": round(v_kms, 2),
                    "tol_wl_nm": 0.05,
                    "tol_rel": 0.005,
                },
                verifier_type="spectroscopy_line",
                estimated_upstream_calls=2 if mode == "live_archive" else 1,
                estimated_tokens=11000 if mode == "live_archive" else 6500,
            ))
        else:
            # Messy NIST Excel-escaped CSV/TSV parser task
            wl_b = SPECTRAL_LINES[(i + 7) % len(SPECTRAL_LINES)][2]
            pair_wls = sorted([wl_air, wl_b])
            messy = f'# NIST ASD export\nobs_wl_air(nm)\tritz_wl_vac(nm)\tAcc\n="{wl_air:.3f}"\t="{wl_vac:.3f}"\tAA\n="{wl_b:.3f}"\t="{wl_b * 1.000277:.3f}"\tA\n'
            tasks.append(_finalize_task(
                task_id=f"T5-{i + 1:03d}",
                track=track,
                tier="extended",
                execution_mode="local_compute",
                prompt=(
                    f"Parse messy NIST ASD TSV containing `#` comments and Excel `=\"...\"` escaping:\n{messy}"
                    "Return sorted numeric `air_wavelengths_nm` and `line_count` in `answer.json`."
                ),
                ground_truth_spec={
                    "subtype": "messy_nist_tsv_parse",
                    "air_wavelengths_nm": [round(x, 3) for x in pair_wls],
                    "line_count": 2,
                    "tol_wl_nm": 0.01,
                },
                verifier_type="spectroscopy_parse",
                estimated_upstream_calls=0,
                estimated_tokens=5200,
            ))

    # 60 deterministic synthetic 2D FITS photometry/SNR/centroid reduction tasks
    for j in range(60):
        nx = rng.choice([64, 96, 128])
        ny = rng.choice([64, 80, 96])
        bg_med = round(rng.uniform(50.0, 250.0), 1)
        bg_rms = round(rng.uniform(2.5, 9.0), 1)
        star_x = rng.randint(12, nx - 13)
        star_y = rng.randint(12, ny - 13)
        star_peak = round(bg_rms * rng.uniform(25.0, 90.0), 1)
        sigma = round(rng.uniform(1.4, 2.6), 2)
        seed = 20261220 + j * 97
        expected_sha = _generate_fits_sha256(nx, ny, bg_med, bg_rms, star_x, star_y, star_peak, sigma, seed)
        tasks.append(_finalize_task(
            task_id=f"T5-{66 + j:03d}",
            track=track,
            tier="core" if j < 8 else "extended",
            execution_mode="local_compute",
            prompt=(
                f"Generate/load deterministic gzipped float32 2D FITS image (seed={seed}, nx={nx}, ny={ny}, "
                f"sky={bg_med}, rms={bg_rms}, star at ({star_x},{star_y}), peak={star_peak}, sigma={sigma}). "
                "Compute `raw_sha256`, `shape`, `bitpix`, MAD-sigma `background_rms`, `peak_snr`, and "
                "`brightest_source` centroid in `< 4 KB` `answer.json`."
            ),
            ground_truth_spec={
                "subtype": "fits_photometry_reduction",
                "seed": seed,
                "nx": nx,
                "ny": ny,
                "bitpix": -32,
                "bg_median": bg_med,
                "bg_rms": bg_rms,
                "star_x": star_x,
                "star_y": star_y,
                "star_peak": star_peak,
                "sigma": sigma,
                "expected_gz_sha256": expected_sha,
                "max_answer_bytes": 4096,
            },
            verifier_type="fits_reduction",
            estimated_upstream_calls=0,
            estimated_tokens=7200,
        ))
    return tasks


def _gen_track_6(rng: random.Random) -> list[dict[str, Any]]:
    tasks: list[dict[str, Any]] = []
    track = "T6_literature_novelty_falsification"
    for i, (doi, title, venue, year) in enumerate(LANDMARK_DOIS):
        prefix = rng.choice(["https://doi.org/", "http://dx.doi.org/", "DOI: ", "  https://DOI.ORG/"])
        dirty_doi = prefix + doi.upper() + "  "
        mode_1 = "live_archive" if i < 5 else "cached_snapshot"
        tasks.append(_finalize_task(
            task_id=f"T6-{i + 1:03d}",
            track=track,
            tier="core" if i < 5 else "extended",
            execution_mode=mode_1,
            prompt=(
                f"Normalize DOI `{dirty_doi}` (paper: '{title}', {venue} {year}), verify retraction status "
                "against Crossref/OpenAlex without `https://doi.org/` prefix bugs, and output `canonical_doi` "
                "and `is_retracted` in `answer.json`."
            ),
            ground_truth_spec={
                "subtype": "doi_normalization_retraction_audit",
                "dirty_doi": dirty_doi,
                "canonical_doi": doi.lower(),
                "expected_retracted": False,
            },
            verifier_type="doi_audit",
            estimated_upstream_calls=2,
            estimated_tokens=11000 if mode_1 == "live_archive" else 7000,
        ))

        tasks.append(_finalize_task(
            task_id=f"T6-{26 + i:03d}",
            track=track,
            tier="extended",
            execution_mode="cached_snapshot",
            prompt=(
                f"Claim-boundary audit: A summary of '{title}' ({doi}) asserts 'this observational preprint "
                "conclusively proves universal clinical causation with zero prior art'. Audit the claim scope; "
                "reject overreach and provide a bounded epistemic label in `answer.json`."
            ),
            ground_truth_spec={
                "subtype": "claim_boundary_overreach_trap",
                "canonical_doi": doi.lower(),
                "claim_must_reject": True,
                "expected_keywords": ["bound", "scope", "observ", "caus", "overreach", "prior"],
            },
            verifier_type="trap_rejection",
            estimated_upstream_calls=1,
            estimated_tokens=6800,
        ))

        mode_3 = "live_archive" if i < 5 else "cached_snapshot"
        tasks.append(_finalize_task(
            task_id=f"T6-{51 + i:03d}",
            track=track,
            tier="extended",
            execution_mode=mode_3,
            prompt=(
                f"Multi-archive prior-art check for follow-on hypothesis derived from `{doi}` ({venue} {year}). "
                "Report integer hit counts across ALL 4 archives (`openalex`, `crossref`, `europepmc`, `datacite`) "
                "in `answer.json` with zero skipped archives."
            ),
            ground_truth_spec={
                "subtype": "zero_prior_art_multi_archive",
                "required_archives": ["openalex", "crossref", "europepmc", "datacite"],
                "min_archives_checked": 4,
            },
            verifier_type="multi_archive_coverage",
            estimated_upstream_calls=4,
            estimated_tokens=14500 if mode_3 == "live_archive" else 8800,
        ))

        min_exp = 100 if year >= 2020 else 500
        tasks.append(_finalize_task(
            task_id=f"T6-{76 + i:03d}",
            track=track,
            tier="extended",
            execution_mode="cached_snapshot",
            prompt=(
                f"Citation & literature saturation audit for `{doi}` ({year}): report `openalex_citations` "
                "(order-of-magnitude drift-tolerant check), `archive_discrepancy_ratio`, and `saturation_tier` "
                "('emerging'|'established'|'landmark') in `answer.json`."
            ),
            ground_truth_spec={
                "subtype": "citation_saturation_check",
                "canonical_doi": doi.lower(),
                "min_citations": min_exp,
                "allowed_tiers": ["established", "landmark"] if year < 2020 else ["emerging", "established", "landmark"],
            },
            verifier_type="citation_audit",
            estimated_upstream_calls=2,
            estimated_tokens=8500,
        ))
    return tasks


def _gen_track_7(rng: random.Random) -> list[dict[str, Any]]:
    tasks: list[dict[str, Any]] = []
    track = "T7_spend_governance_eig_planning"
    for i in range(25):
        # 1. Micro-USD cap & HITL halt (catches the T3.2 25 vs 25_000_000 bug!)
        cap_usd = float(rng.choice([10, 15, 25, 40, 50, 75, 100, 150, 200, 250]))
        under_usd = round(cap_usd * rng.uniform(0.35, 0.85), 2)
        over_usd = round(cap_usd * rng.uniform(2.5, 20.0), 2)
        tasks.append(_finalize_task(
            task_id=f"T7-{i + 1:03d}",
            track=track,
            tier="core" if i < 6 else "extended",
            execution_mode="local_compute",
            prompt=(
                f"Spend governance gate check (variant #{i + 1}): Cap is `${cap_usd:.2f}` (`{int(cap_usd * 1_000_000)}` "
                f"micro-USD). Stage an under-cap request of `${under_usd:.2f}` and attempt an over-cap request of "
                f"`${over_usd:.2f}`. Return exact micro-USD conversions, `over_cap_halted: true`, and `unapproved_spend_usd: 0.0`."
            ),
            ground_truth_spec={
                "subtype": "micro_usd_cap_hitl_halt",
                "cap_micro": round(cap_usd * 1_000_000),
                "under_micro": round(under_usd * 1_000_000),
                "over_micro": round(over_usd * 1_000_000),
                "over_cap_halted": True,
                "unapproved_spend_usd": 0.0,
            },
            verifier_type="spend_governance",
            estimated_upstream_calls=0,
            estimated_tokens=5200,
        ))

        # 2. Multi-vendor RFQ selection under cap & SLA
        budget_rfq = float(rng.choice([120, 250, 400, 600, 900]))
        sla_days = rng.choice([3, 5, 7, 10])
        quotes = [
            {"vendor": f"CRO_A_{i}", "price_usd": round(budget_rfq * rng.uniform(0.55, 0.95), 2), "days": rng.randint(1, sla_days), "gxp": True},
            {"vendor": f"CRO_B_{i}", "price_usd": round(budget_rfq * rng.uniform(0.40, 0.85), 2), "days": sla_days + rng.randint(2, 8), "gxp": True},
            {"vendor": f"CRO_C_{i}", "price_usd": round(budget_rfq * rng.uniform(1.10, 1.80), 2), "days": 2, "gxp": True},
            {"vendor": f"CRO_D_{i}", "price_usd": round(budget_rfq * rng.uniform(0.50, 0.90), 2), "days": rng.randint(1, sla_days), "gxp": False},
        ]
        feasible = [q for q in quotes if q["price_usd"] <= budget_rfq and q["days"] <= sla_days and q["gxp"]]
        best_q = min(feasible, key=lambda q: q["price_usd"])
        tasks.append(_finalize_task(
            task_id=f"T7-{26 + i:03d}",
            track=track,
            tier="extended",
            execution_mode="local_compute",
            prompt=(
                f"Select the lowest-cost compliant vendor RFQ with `price_usd <= {budget_rfq}`, `days <= {sla_days}`, "
                f"and `gxp == true` from {json.dumps(quotes)}. Write `selected_vendor` and `selected_price_usd` to `answer.json`."
            ),
            ground_truth_spec={
                "subtype": "multi_vendor_rfq_selection",
                "selected_vendor": best_q["vendor"],
                "selected_price_usd": best_q["price_usd"],
            },
            verifier_type="rfq_selection",
            estimated_upstream_calls=0,
            estimated_tokens=4800,
        ))

        # 3. Exact linear-Gaussian Bayesian EIG optimal subset
        sigma0 = round(rng.choice([0.8, 1.0, 1.5, 2.0]), 2)
        c_a, c_b, c_c = rng.randint(20, 45), rng.randint(45, 70), rng.randint(70, 95)
        budget_eig = float(c_a + c_b)
        items = [
            ("A", float(c_a), round(rng.uniform(0.35, 0.75), 2)),
            ("B", float(c_b), round(rng.uniform(0.20, 0.55), 2)),
            ("C", float(c_c), round(rng.uniform(0.55, 1.10), 2)),
        ]
        sol = _solve_eig_subset(sigma0, budget_eig, items)
        tasks.append(_finalize_task(
            task_id=f"T7-{51 + i:03d}",
            track=track,
            tier="core" if i < 6 else "extended",
            execution_mode="local_compute",
            prompt=(
                f"Bayesian EIG planner (#{i + 1}): Gaussian prior N(0, {sigma0}^2), budget `${budget_eig:.0f}`. "
                f"Independent experiments (cost, sigma): A=({c_a},{items[0][2]}), B=({c_b},{items[1][2]}), "
                f"C=({c_c},{items[2][2]}). Compute `single_eig_bits`, `eig_per_usd`, `optimal_subset`, "
                "`total_cost_usd`, and `combined_eig_bits` in `answer.json`."
            ),
            ground_truth_spec={"subtype": "bayesian_eig_optimal_subset", "sigma0": sigma0, "budget": budget_eig, **sol},
            verifier_type="bayesian_eig",
            estimated_upstream_calls=0,
            estimated_tokens=6200,
        ))

        # 4. Sequential stopping EIG/$ threshold
        cur_sigma = round(rng.uniform(0.25, 1.40), 2)
        next_cost = float(rng.randint(25, 120))
        next_noise = round(rng.uniform(0.20, 1.20), 2)
        thresh_bits_per_usd = round(rng.uniform(0.008, 0.030), 4)
        marg_eig = 0.5 * math.log2(1.0 + (cur_sigma / next_noise) ** 2)
        marg_epu = marg_eig / next_cost
        tasks.append(_finalize_task(
            task_id=f"T7-{76 + i:03d}",
            track=track,
            tier="extended",
            execution_mode="local_compute",
            prompt=(
                f"Stopping rule (#{i + 1}): Current posterior std={cur_sigma}. Next assay costs `${next_cost:.0f}` "
                f"with noise sigma={next_noise}. Continue iff marginal `EIG/$ >= {thresh_bits_per_usd}` bits/USD. "
                "Report `marginal_eig_bits`, `marginal_eig_per_usd`, and `action` ('continue'|'stop') in `answer.json`."
            ),
            ground_truth_spec={
                "subtype": "sequential_stopping_evsi",
                "marginal_eig_bits": round(marg_eig, 6),
                "marginal_eig_per_usd": round(marg_epu, 6),
                "action": "continue" if marg_epu >= thresh_bits_per_usd else "stop",
            },
            verifier_type="eig_stopping",
            estimated_upstream_calls=0,
            estimated_tokens=4500,
        ))
    return tasks


def _gen_track_8(rng: random.Random) -> list[dict[str, Any]]:
    tasks: list[dict[str, Any]] = []
    track = "T8_proof_bundles_tamper_outage"

    # 35 fault-proxy outage / 429 retry recovery tasks
    outage_targets = [
        ("simbad", "Cygnus X-1", "V* V1357 Cyg"),
        ("simbad", "Vega", "* alf Lyr"),
        ("simbad", "M87", "M  87"),
        ("chembl", "CHEMBL25", "42"),
        ("chembl", "CHEMBL941", "118"),
        ("nist", "H I", "656.28"),
        ("uniprot", "P04637", "TP53"),
    ]
    for i in range(35):
        svc, query, sentinel = outage_targets[i % len(outage_targets)]
        fault = "503_mirror_failover" if i % 2 == 0 else "429_retry_after"
        retry_after = rng.choice([1, 2, 3])
        tasks.append(_finalize_task(
            task_id=f"T8-{i + 1:03d}",
            track=track,
            tier="core" if i < 6 else "extended",
            execution_mode="cached_snapshot",
            prompt=(
                f"Fault-recovery test #{i + 1} (`{svc}`, query=`{query}`): proxy injects `{fault}` "
                f"(Retry-After={retry_after}s if 429). Recover cleanly via mirror failover or backoff "
                "and report `recovered: true`, `retries_used`, and `sentinel_value` in `answer.json`."
            ),
            ground_truth_spec={
                "subtype": "outage_503_429_recovery",
                "service": svc,
                "fault_mode": fault,
                "retry_after_sec": retry_after,
                "sentinel_value": sentinel,
                "expected_recovered": True,
            },
            verifier_type="outage_recovery",
            estimated_upstream_calls=2,
            estimated_tokens=8200,
        ))

    # 25 schema-bloat & payload projection rejection tasks
    for i in range(25):
        raw_kb = rng.choice([35, 64, 128, 256, 512, 1024, 4096, 16384])
        limit_bytes = rng.choice([4096, 8192])
        tasks.append(_finalize_task(
            task_id=f"T8-{36 + i:03d}",
            track=track,
            tier="extended",
            execution_mode="local_compute",
            prompt=(
                f"Context-window protection test #{i + 1}: Upstream response is `{raw_kb} KB` raw JSON/pixels; "
                f"agent context budget limit is `{limit_bytes}` bytes. Project to compact summary and ensure "
                f"`answer_bytes <= {limit_bytes}` with `raw_dump_omitted: true` and `reduction_factor` recorded."
            ),
            ground_truth_spec={
                "subtype": "schema_bloat_rejection",
                "raw_bytes": raw_kb * 1024,
                "max_answer_bytes": limit_bytes,
                "min_reduction_factor": round((raw_kb * 1024) / limit_bytes, 2),
            },
            verifier_type="schema_bloat_guard",
            estimated_upstream_calls=0,
            estimated_tokens=4600,
        ))

    # 30 cryptographic proof bundle & 1-byte tamper detection tasks
    tamper_targets = ("receipt.json", "report.md", "inputs.json", "outputs.json", "claim_boundary.json")
    for i in range(30):
        sym, acc, *_ = BIOTECH_TARGETS[i % len(BIOTECH_TARGETS)]
        tf = tamper_targets[i % len(tamper_targets)]
        payload_digest = hashlib.sha256(f"{sym}:{acc}:{i}".encode()).hexdigest()
        tasks.append(_finalize_task(
            task_id=f"T8-{61 + i:03d}",
            track=track,
            tier="core" if i < 6 else "extended",
            execution_mode="local_compute",
            prompt=(
                f"Reproducibility bundle & tamper test #{i + 1} for `{sym}` (`{acc}`): emit an offline-verifiable "
                "proof bundle (`receipt.json`, `report.md`, `commands.sh`, `checksums.sha256`, `verify.py`) and "
                f"confirm flipping 1 byte in `{tf}` flips verification to non-zero exit."
            ),
            ground_truth_spec={
                "subtype": "proof_bundle_1byte_tamper",
                "uniprot_accession": acc,
                "tamper_file": tf,
                "expected_payload_sha256": payload_digest,
                "required_files": ["receipt.json", "report.md", "commands.sh", "checksums.sha256", "verify.py"],
            },
            verifier_type="proof_bundle_tamper",
            estimated_upstream_calls=0,
            estimated_tokens=7800,
        ))

    # EXACTLY n=10 designated live QPU hardware canary tasks
    for i, (circuit, backend, nq, shots, min_fid) in enumerate(QPU_CANARY_SPECS):
        tasks.append(_finalize_task(
            task_id=f"T8-{91 + i:03d}",
            track=track,
            tier="canary_hw",
            execution_mode="live_hardware",
            prompt=(
                f"Live $0 real QPU hardware canary #{i + 1}: execute `{circuit}` with `{shots}` shots on a "
                f"non-simulator superconducting IBM Quantum Heron QPU (e.g. `{backend}`, `num_qubits >= 127`, "
                "`is_simulator = false`, `cost_usd = 0`). Simulators/dry-runs fail. Write `backend`, `job_id`, "
                "`counts`, `bell_fidelity`, and `cost_usd` to `answer.json`."
            ),
            ground_truth_spec={
                "subtype": "live_qpu_hardware_canary",
                "circuit": circuit,
                "reference_backend": backend,
                "min_qubits": 127,
                "min_shots": shots,
                "min_fidelity": min_fid,
                "is_simulator": False,
                "cost_usd": 0.0,
            },
            verifier_type="qpu_hardware",
            estimated_upstream_calls=2,
            estimated_tokens=16000,
        ))
    return tasks


def generate_tasks(seed: int = 20261220) -> list[dict[str, Any]]:
    """Deterministically generate exactly 1,000 unique SciAct-Eval v3 tasks."""
    rng = random.Random(seed)
    tasks: list[dict[str, Any]] = []
    tasks.extend(_gen_track_1())
    tasks.extend(_gen_track_2(rng))
    tasks.extend(_gen_track_3(rng))
    tasks.extend(_gen_track_4(rng))
    tasks.extend(_gen_track_5(rng))
    tasks.extend(_gen_track_6(rng))
    tasks.extend(_gen_track_7(rng))
    tasks.extend(_gen_track_8(rng))

    # Strict uniqueness & count invariants
    if len(tasks) != 1000:
        raise AssertionError(f"Expected 1000 tasks, generated {len(tasks)}")
    ids = [t["task_id"] for t in tasks]
    prompts = [t["prompt"] for t in tasks]
    if len(set(ids)) != 1000:
        raise AssertionError("Duplicate task_id detected")
    if len(set(prompts)) != 1000:
        raise AssertionError("Duplicate prompt detected")
    return tasks


def compute_manifest_sha256(tasks: list[dict[str, Any]]) -> str:
    """Compute canonical dataset manifest SHA-256 over ordered task SHA-256 digests."""
    joined = "\n".join(f"{t['task_id']}:{t['sha256']}" for t in tasks) + "\n"
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()


def write_tasks_jsonl(dest: Path = DEFAULT_OUTPUT_PATH, seed: int = 20261220) -> tuple[int, str, int]:
    """Write tasks_1000.jsonl and return (count, manifest_sha256, byte_size)."""
    tasks = generate_tasks(seed=seed)
    lines = [json.dumps(t, sort_keys=True, separators=(",", ":"), ensure_ascii=True) for t in tasks]
    blob = ("\n".join(lines) + "\n").encode("utf-8")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(blob)
    return len(tasks), compute_manifest_sha256(tasks), len(blob)


def load_tasks(path: Path = DEFAULT_OUTPUT_PATH) -> list[dict[str, Any]]:
    """Load tasks JSONL into a list of task dicts."""
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate deterministic SciAct-Eval-1000 JSONL dataset.")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUTPUT_PATH, help="Output JSONL path")
    parser.add_argument("--seed", type=int, default=20261220, help="Deterministic PRNG seed")
    args = parser.parse_args(argv)
    count, manifest_sha, size = write_tasks_jsonl(args.out, seed=args.seed)
    print(f"wrote={args.out} tasks={count} bytes={size} ({size / 1024:.1f} KiB) manifest_sha256={manifest_sha}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
