#!/usr/bin/env python3
"""Fetch and cache real entries from Anthropic's public Claude Conjectures catalog.

Source: https://conjectures.claude.com/data/index.json (static public catalog JSON,
Dec 17, 2026 Catalog I: Genome Gazing — 270 real conjectures/findings across 8 sections).
Zero fabricated entries: every emitted record carries its exact official id, version,
status, section, released_at, content_sha256, source_url, and data_url.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import json
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

CATALOG_BASE = "https://conjectures.claude.com"
INDEX_URL = f"{CATALOG_BASE}/data/index.json"
USER_AGENT = "TOORUS-Conjectures-Auditor/1.0 (+https://research.shunyaekam.com)"
OUT_DIR = Path(__file__).resolve().parent

# 40 diverse, real conjectures spanning all 8 catalog sections and major kingdoms:
# - All 5 pilot entries (CC-01=#22, CC-02=#32, CC-03=#25, CC-04=#4, CC-05=#31)
# - All 4 "finding" entries (#31, #32, #33, #34)
# - All 3 "central-dogma" entries (#24, #26, #40)
# - 30 additional high-signal entries across gene-editors, genetic-codes, splicing,
#   genome-rearrangement, mobile-dna, cellular-complexity, and animals-and-humans.
CURATED_AUDIT_SPECS: dict[str, dict[str, Any]] = {
    # --- Central dogma (3/3) ---
    "24": {
        "pilot_id": None,
        "organism_group": "Protist (Marine Kinetoplastid)",
        "novelty_query": "kinetoplastid mitochondrial mRNA guide RNA template",
        "domain_calls": [
            {"endpoint": "tu.europepmc.search", "params": {"query": "kinetoplastid AND \"guide RNA\" AND mitochondrial AND template", "page_size": 8}, "label": "EuropePMC kinetoplastid gRNA template check"},
        ],
    },
    "26": {
        "pilot_id": None,
        "organism_group": "Human (Mammal)",
        "novelty_query": "RNase L cleaved mRNA religation translation human",
        "domain_calls": [
            {"endpoint": "bio.target.dossier", "params": {"gene_symbol": "RNASEL", "max_trials": 5, "max_papers": 5}, "label": "RNASEL 5-source human target dossier"},
            {"endpoint": "tu.europepmc.search", "params": {"query": "\"RNase L\" AND (religat* OR \"re-ligat*\") AND mRNA", "page_size": 8}, "label": "EuropePMC RNase L mRNA religation prior art"},
        ],
    },
    "40": {
        "pilot_id": None,
        "organism_group": "Green Alga / Marine Plankton",
        "novelty_query": "green algal endosymbiont RNA editing stop codon marine plankton",
        "domain_calls": [
            {"endpoint": "tu.europepmc.search", "params": {"query": "endosymbiont AND \"RNA editing\" AND \"stop codon\" AND plankton", "page_size": 8}, "label": "EuropePMC endosymbiont stop-codon editing check"},
        ],
    },
    # --- Animals & humans (6) ---
    "22": {
        "pilot_id": "CC-01",
        "organism_group": "Shark (Vertebrate)",
        "novelty_query": "GPR139 shark olfactory receptor",
        "domain_calls": [
            {"endpoint": "bio.target.dossier", "params": {"gene_symbol": "GPR139", "max_trials": 5, "max_papers": 5}, "label": "GPR139 5-source human target dossier"},
            {"endpoint": "tu.uniprot.search", "params": {"query": "GPR139 AND (shark OR Chondrichthyes OR Elasmobranchii)", "size": 8}, "label": "UniProt shark/elasmobranch GPR139 records"},
        ],
    },
    "25": {
        "pilot_id": "CC-03",
        "organism_group": "Human (Vertebrates)",
        "novelty_query": "LINC03112 human peptide conserved",
        "domain_calls": [
            {"endpoint": "tu.mygene.query", "params": {"q": "LINC03112", "size": 5}, "label": "MyGene LINC03112 annotation"},
            {"endpoint": "tu.uniprot.search", "params": {"query": "LINC03112", "size": 8}, "label": "UniProt LINC03112 protein records"},
        ],
    },
    "38": {
        "pilot_id": None,
        "organism_group": "Hummingbird (Bird)",
        "novelty_query": "hummingbird MHC class I CD8 T cell loss",
        "domain_calls": [
            {"endpoint": "tu.uniprot.search", "params": {"query": "CD8A AND (Trochilidae OR hummingbird OR Calypte)", "size": 8}, "label": "UniProt hummingbird CD8A check"},
            {"endpoint": "tu.europepmc.search", "params": {"query": "hummingbird AND \"MHC class I\" AND CD8", "page_size": 8}, "label": "EuropePMC hummingbird MHC-I/CD8 prior art"},
        ],
    },
    "111": {
        "pilot_id": None,
        "organism_group": "Hippopotamus (Mammal)",
        "novelty_query": "hippopotamus heavy-chain-only IgG antibody",
        "domain_calls": [
            {"endpoint": "tu.uniprot.search", "params": {"query": "IgG AND Hippopotamus", "size": 8}, "label": "UniProt hippopotamus IgG check"},
            {"endpoint": "tu.europepmc.search", "params": {"query": "hippopotamus AND (\"heavy-chain-only\" OR VHH OR nanobody) AND IgG", "page_size": 8}, "label": "EuropePMC hippo heavy-chain IgG prior art"},
        ],
    },
    "35": {
        "pilot_id": None,
        "organism_group": "Sponge / Cnidarian (Animal)",
        "novelty_query": "sponge cnidarian histidine biosynthesis pathway",
        "domain_calls": [
            {"endpoint": "chem.compound.profile", "params": {"compound": "L-histidine", "max_assays": 5}, "label": "L-histidine compound profile"},
            {"endpoint": "tu.europepmc.search", "params": {"query": "(sponge OR cnidarian) AND \"histidine biosynthesis\"", "page_size": 8}, "label": "EuropePMC metazoan histidine biosynthesis check"},
        ],
    },
    "14": {
        "pilot_id": None,
        "organism_group": "Jerboa (Mammal)",
        "novelty_query": "jerboa gamma-delta T cell receptor gene loss",
        "domain_calls": [
            {"endpoint": "tu.uniprot.search", "params": {"query": "TRGC AND (Jaculus OR jerboa)", "size": 8}, "label": "UniProt jerboa TRGC check"},
            {"endpoint": "tu.europepmc.search", "params": {"query": "jerboa AND \"gamma-delta\" AND \"T cell\"", "page_size": 8}, "label": "EuropePMC jerboa gamma-delta T cell check"},
        ],
    },
    # --- Cellular complexity (5) ---
    "32": {
        "pilot_id": "CC-02",
        "organism_group": "Bacterium (E. coli)",
        "novelty_query": "ebgA galactosyl-hydroxylysine Escherichia coli",
        "domain_calls": [
            {"endpoint": "chem.compound.profile", "params": {"compound": "galactosylhydroxylysine", "max_assays": 5}, "label": "Galactosyl-hydroxylysine compound profile"},
            {"endpoint": "tu.uniprot.search", "params": {"query": "gene:ebgA AND organism_id:83333", "size": 5}, "label": "UniProt E. coli K-12 ebgA"},
        ],
    },
    "161": {
        "pilot_id": None,
        "organism_group": "Archaea / Uncultured (Coastal Mud)",
        "novelty_query": "X11 lineage Asgard archaea eukaryotes",
        "domain_calls": [
            {"endpoint": "gtdb.taxon.lookup", "params": {"query": "Asgardarchaeota", "limit": 8}, "label": "GTDB Asgardarchaeota lookup"},
            {"endpoint": "tu.europepmc.search", "params": {"query": "X11 AND Asgard AND archaea", "page_size": 8}, "label": "EuropePMC X11 Asgard archaea check"},
        ],
    },
    "208": {
        "pilot_id": None,
        "organism_group": "Bacteria",
        "novelty_query": "bacterial homologs Orai calcium channel",
        "domain_calls": [
            {"endpoint": "bio.target.dossier", "params": {"gene_symbol": "ORAI1", "max_trials": 5, "max_papers": 5}, "label": "Human ORAI1 reference dossier"},
            {"endpoint": "tu.uniprot.search", "params": {"query": "Orai AND taxonomy_id:2", "size": 8}, "label": "UniProt bacterial Orai search"},
        ],
    },
    "293": {
        "pilot_id": None,
        "organism_group": "Marine Bacterium",
        "novelty_query": "bacterial tubulin fold without CCT chaperonin",
        "domain_calls": [
            {"endpoint": "tu.uniprot.search", "params": {"query": "(BtubA OR BtubB) AND taxonomy_id:2", "size": 8}, "label": "UniProt bacterial tubulin records"},
            {"endpoint": "tu.europepmc.search", "params": {"query": "\"bacterial tubulin\" AND CCT", "page_size": 8}, "label": "EuropePMC bacterial tubulin + CCT check"},
        ],
    },
    "181": {
        "pilot_id": None,
        "organism_group": "Protist (Ciliate)",
        "novelty_query": "ciliate aerobic bacterium organelle N-terminal targeting sequence",
        "domain_calls": [
            {"endpoint": "tu.europepmc.search", "params": {"query": "ciliate AND endosymbiont AND \"targeting sequence\" AND organelle", "page_size": 8}, "label": "EuropePMC ciliate targeting-sequence organelle check"},
        ],
    },
    # --- Gene editors (7) ---
    "31": {
        "pilot_id": "CC-05",
        "organism_group": "Phage / Virus",
        "novelty_query": "FRIDGE RNA-guided RuvC phage DNA nuclease",
        "domain_calls": [
            {"endpoint": "tu.uniprot.search", "params": {"query": "RuvC AND phage AND nuclease", "size": 6}, "label": "UniProt phage RuvC nuclease baseline"},
            {"endpoint": "tu.europepmc.search", "params": {"query": "FRIDGE AND (nuclease OR RuvC OR \"RNA-guided\")", "page_size": 8}, "label": "EuropePMC exact FRIDGE check"},
        ],
    },
    "33": {
        "pilot_id": None,
        "organism_group": "Stony Coral (Cnidarian)",
        "novelty_query": "stony coral Eco29kI restriction enzyme homolog",
        "domain_calls": [
            {"endpoint": "tu.uniprot.search", "params": {"query": "Eco29kI", "size": 8}, "label": "UniProt Eco29kI homolog records"},
            {"endpoint": "tu.europepmc.search", "params": {"query": "Eco29kI AND coral", "page_size": 8}, "label": "EuropePMC coral Eco29kI check"},
        ],
    },
    "44": {
        "pilot_id": None,
        "organism_group": "Giant Virus",
        "novelty_query": "giant virus zinc-finger array fused nuclease DNA",
        "domain_calls": [
            {"endpoint": "tu.europepmc.search", "params": {"query": "\"giant virus\" AND \"zinc finger\" AND nuclease", "page_size": 8}, "label": "EuropePMC giant virus ZFN check"},
        ],
    },
    "37": {
        "pilot_id": None,
        "organism_group": "Bacterium (Wolbachia / Insect)",
        "novelty_query": "Wolbachia TALE-like protein insect rRNA mutation",
        "domain_calls": [
            {"endpoint": "gtdb.taxon.lookup", "params": {"query": "Wolbachia", "limit": 5}, "label": "GTDB Wolbachia taxonomy"},
            {"endpoint": "tu.europepmc.search", "params": {"query": "Wolbachia AND TALE AND rRNA", "page_size": 8}, "label": "EuropePMC Wolbachia TALE rRNA check"},
        ],
    },
    "51": {
        "pilot_id": None,
        "organism_group": "Phage / Virus",
        "novelty_query": "phage GIY-YIG nuclease two-base repeat DNA recognition",
        "domain_calls": [
            {"endpoint": "tu.uniprot.search", "params": {"query": "GIY-YIG AND phage AND nuclease", "size": 8}, "label": "UniProt phage GIY-YIG records"},
        ],
    },
    "282": {
        "pilot_id": None,
        "organism_group": "Phage / Virus",
        "novelty_query": "Cas12f phage degenerate RuvC fused GIY-YIG",
        "domain_calls": [
            {"endpoint": "tu.europepmc.search", "params": {"query": "Cas12f AND \"GIY-YIG\"", "page_size": 8}, "label": "EuropePMC Cas12f + GIY-YIG fusion check"},
        ],
    },
    "283": {
        "pilot_id": None,
        "organism_group": "Eukaryotes (Fanzor)",
        "novelty_query": "Fanzor fused nucleic acid modifying enzyme",
        "domain_calls": [
            {"endpoint": "tu.uniprot.search", "params": {"query": "Fanzor", "size": 8}, "label": "UniProt Fanzor records"},
            {"endpoint": "tu.europepmc.search", "params": {"query": "Fanzor AND (deaminase OR methyltransferase OR fusion)", "page_size": 8}, "label": "EuropePMC Fanzor fusion prior art"},
        ],
    },
    # --- Genetic codes (6) ---
    "4": {
        "pilot_id": "CC-04",
        "organism_group": "Bacterium (Solirubrobacterales)",
        "novelty_query": "Solirubrobacterales homocysteate GAA codon reassignment",
        "domain_calls": [
            {"endpoint": "chem.compound.profile", "params": {"compound": "homocysteic acid", "max_assays": 5}, "label": "Homocysteic acid compound profile"},
            {"endpoint": "gtdb.taxon.lookup", "params": {"query": "Solirubrobacterales", "limit": 8}, "label": "GTDB Solirubrobacterales taxonomy"},
        ],
    },
    "72": {
        "pilot_id": None,
        "organism_group": "Soil Virus / Phage",
        "novelty_query": "soil virus tRNA pentaplet five-base codon UUACC",
        "domain_calls": [
            {"endpoint": "tu.europepmc.search", "params": {"query": "tRNA AND (\"five-base\" OR quintuplet OR \"5-base\") AND (phage OR virus)", "page_size": 8}, "label": "EuropePMC viral 5-base tRNA check"},
        ],
    },
    "5": {
        "pilot_id": None,
        "organism_group": "Alga (Emiliania huxleyi)",
        "novelty_query": "Emiliania huxleyi sense strand modified DNA base",
        "domain_calls": [
            {"endpoint": "tu.europepmc.search", "params": {"query": "\"Emiliania huxleyi\" AND \"modified base\" AND strand", "page_size": 8}, "label": "EuropePMC E. huxleyi modified base check"},
        ],
    },
    "29": {
        "pilot_id": None,
        "organism_group": "Virus / Phage",
        "novelty_query": "viral tRNA two anticodon loops 8-16 nucleotide codon",
        "domain_calls": [
            {"endpoint": "tu.europepmc.search", "params": {"query": "tRNA AND \"two anticodon\" AND (phage OR virus)", "page_size": 8}, "label": "EuropePMC dual-anticodon viral tRNA check"},
        ],
    },
    "27": {
        "pilot_id": None,
        "organism_group": "Wastewater Phage",
        "novelty_query": "wastewater phage replace adenine thymine modified bases",
        "domain_calls": [
            {"endpoint": "tu.europepmc.search", "params": {"query": "phage AND (\"modified adenine\" OR Z-genome OR diaminopurine) AND thymine", "page_size": 8}, "label": "EuropePMC phage A/T base substitution check"},
        ],
    },
    "48": {
        "pilot_id": None,
        "organism_group": "Bacterium (SR1 / Absconditabacteria)",
        "novelty_query": "SR1 Absconditabacteria variant genetic code host translation",
        "domain_calls": [
            {"endpoint": "gtdb.taxon.lookup", "params": {"query": "Absconditabacteria", "limit": 8}, "label": "GTDB Absconditabacteria taxonomy"},
        ],
    },
    # --- Genome rearrangement (4) ---
    "52": {
        "pilot_id": None,
        "organism_group": "Shark (Vertebrate)",
        "novelty_query": "shark CD3 somatic deletion piggyBac transposon",
        "domain_calls": [
            {"endpoint": "tu.europepmc.search", "params": {"query": "shark AND CD3 AND piggyBac", "page_size": 8}, "label": "EuropePMC shark CD3 piggyBac check"},
        ],
    },
    "8": {
        "pilot_id": None,
        "organism_group": "Lamprey (Vertebrate)",
        "novelty_query": "lamprey VLRB loss of heterozygosity telomere",
        "domain_calls": [
            {"endpoint": "tu.uniprot.search", "params": {"query": "VLRB AND lamprey", "size": 8}, "label": "UniProt lamprey VLRB records"},
            {"endpoint": "tu.europepmc.search", "params": {"query": "lamprey AND VLRB AND \"loss of heterozygosity\"", "page_size": 8}, "label": "EuropePMC lamprey VLRB LOH check"},
        ],
    },
    "49": {
        "pilot_id": None,
        "organism_group": "Moth / Butterfly (Insect)",
        "novelty_query": "Lepidoptera moth butterfly chromosome fragments joined",
        "domain_calls": [
            {"endpoint": "tu.europepmc.search", "params": {"query": "Lepidoptera AND chromosome AND (\"short fragments\" OR chromothripsis OR rearrangement)", "page_size": 8}, "label": "EuropePMC Lepidoptera chromosome assembly check"},
        ],
    },
    "50": {
        "pilot_id": None,
        "organism_group": "Sea Cucumber (Invertebrate)",
        "novelty_query": "sea cucumber receptor somatic transposition",
        "domain_calls": [
            {"endpoint": "tu.europepmc.search", "params": {"query": "\"sea cucumber\" AND \"somatic transposition\"", "page_size": 8}, "label": "EuropePMC sea cucumber somatic transposition check"},
        ],
    },
    # --- Mobile DNA (5) ---
    "34": {
        "pilot_id": None,
        "organism_group": "Animals (Polinton Transposons)",
        "novelty_query": "animal Polinton transposon DNA polymerase intein",
        "domain_calls": [
            {"endpoint": "tu.uniprot.search", "params": {"query": "intein AND Polinton", "size": 8}, "label": "UniProt Polinton intein records"},
            {"endpoint": "tu.europepmc.search", "params": {"query": "Polinton AND intein", "page_size": 8}, "label": "EuropePMC Polinton intein prior art"},
        ],
    },
    "298": {
        "pilot_id": None,
        "organism_group": "Obelisks / Bacteria",
        "novelty_query": "obelisk viroid-like RNA Oblin-1 stem-loop promoter",
        "domain_calls": [
            {"endpoint": "tu.europepmc.search", "params": {"query": "obelisk AND (\"Oblin-1\" OR Oblin) AND promoter", "page_size": 8}, "label": "EuropePMC obelisk Oblin-1 promoter check"},
        ],
    },
    "68": {
        "pilot_id": None,
        "organism_group": "Freshwater T4-like Phage",
        "novelty_query": "T4-like phage 16S ribosomal RNA host ribosome",
        "domain_calls": [
            {"endpoint": "tu.europepmc.search", "params": {"query": "\"T4-like\" AND \"16S\" AND phage AND ribosome", "page_size": 8}, "label": "EuropePMC T4 phage 16S rRNA check"},
        ],
    },
    "110": {
        "pilot_id": None,
        "organism_group": "Gut Bacteria (Clostridia)",
        "novelty_query": "gut Clostridia horizontal gene transfer reverse transcribe mRNA",
        "domain_calls": [
            {"endpoint": "gtdb.taxon.lookup", "params": {"query": "Clostridia", "limit": 5}, "label": "GTDB Clostridia taxonomy"},
            {"endpoint": "tu.europepmc.search", "params": {"query": "Clostridia AND \"reverse transcr\" AND mRNA AND transfer", "page_size": 8}, "label": "EuropePMC Clostridia mRNA RT-HGT check"},
        ],
    },
    "39": {
        "pilot_id": None,
        "organism_group": "Fungus (Mucorales Mold)",
        "novelty_query": "Mucorales giant virus extrachromosomal DNA genome",
        "domain_calls": [
            {"endpoint": "tu.europepmc.search", "params": {"query": "Mucorales AND \"giant virus\" AND extrachromosomal", "page_size": 8}, "label": "EuropePMC Mucorales giant-virus DNA check"},
        ],
    },
    # --- Splicing (4) ---
    "1": {
        "pilot_id": None,
        "organism_group": "Protist (Stalked Ciliate)",
        "novelty_query": "stalked ciliate 1-nucleotide 2-nucleotide microexon splicing",
        "domain_calls": [
            {"endpoint": "tu.europepmc.search", "params": {"query": "ciliate AND (\"1-nucleotide\" OR \"2-nucleotide\" OR microexon) AND splicing", "page_size": 8}, "label": "EuropePMC ciliate ultra-short exon splicing check"},
        ],
    },
    "69": {
        "pilot_id": None,
        "organism_group": "Archaea (Asgard)",
        "novelty_query": "Asgard archaea EndA RtcB mRNA splicing",
        "domain_calls": [
            {"endpoint": "tu.uniprot.search", "params": {"query": "(EndA OR RtcB) AND Asgardarchaeota", "size": 8}, "label": "UniProt Asgard EndA/RtcB records"},
            {"endpoint": "tu.europepmc.search", "params": {"query": "Asgard AND (EndA OR RtcB) AND \"mRNA splicing\"", "page_size": 8}, "label": "EuropePMC Asgard EndA/RtcB mRNA splicing check"},
        ],
    },
    "297": {
        "pilot_id": None,
        "organism_group": "Spider / Horseshoe Crab (Chelicerate)",
        "novelty_query": "spider horseshoe crab BTB zinc finger trans-splicing",
        "domain_calls": [
            {"endpoint": "tu.europepmc.search", "params": {"query": "(spider OR \"horseshoe crab\" OR chelicerate) AND \"trans-splicing\" AND BTB", "page_size": 8}, "label": "EuropePMC chelicerate BTB trans-splicing check"},
        ],
    },
    "2": {
        "pilot_id": None,
        "organism_group": "Green Alga (Cladophora)",
        "novelty_query": "Cladophora chloroplast frameshifted gene mRNA splicing",
        "domain_calls": [
            {"endpoint": "tu.europepmc.search", "params": {"query": "Cladophora AND chloroplast AND frameshift", "page_size": 8}, "label": "EuropePMC Cladophora chloroplast frameshift check"},
        ],
    },
}


def strip_md(text: str) -> str:
    """Light markdown cleanup for titles and concise summaries."""
    cleaned = re.sub(r"\*+([^*]+)\*+", r"\1", text or "")
    cleaned = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


_STOPWORDS = frozenset(
    {
        "a", "an", "the", "and", "or", "but", "of", "in", "on", "at", "to", "for", "with", "from", "by",
        "as", "is", "are", "was", "were", "be", "been", "being", "may", "might", "could", "can", "would",
        "should", "will", "shall", "do", "does", "did", "have", "has", "had", "that", "this", "these",
        "those", "their", "its", "them", "they", "some", "many", "most", "more", "less", "few", "two",
        "three", "four", "five", "one", "single", "both", "all", "into", "onto", "over", "under", "after",
        "before", "between", "through", "during", "without", "within", "about", "across", "among",
        "around", "than", "then", "also", "only", "even", "still", "very", "such", "like", "make", "makes",
        "made", "carry", "carries", "carried", "encode", "encodes", "encoded", "read", "reads", "appear",
        "appears", "appeared", "suggest", "suggests", "show", "shows", "found", "find", "seem", "seems",
        "use", "uses", "used", "using", "own", "new", "novel", "other", "another", "same", "each", "every",
        "while", "when", "where", "which", "who", "whose", "perhaps", "possibly", "probably", "mainly",
        "mostly", "nearly", "almost", "often", "sometimes", "usually", "normally", "actually", "instead",
        "either", "neither", "not", "no", "nor", "non", "per", "via", "vs", "yet", "part", "form",
        "type", "kind", "way", "case", "cases", "group", "groups", "clade", "lineage", "lineages", "species",
        "organism", "organisms", "unknown", "unidentified", "unnamed", "probable", "possible", "likely",
        "putative", "predicted", "apparent", "apparently", "replace", "replaces", "replaced", "turn", "turns",
    }
)

_HIGH_LEVEL_TOPICS = {
    "Bacteria": "Bacteria",
    "Archaea": "Archaea",
    "Phages": "Phage / Virus",
    "Viruses": "Virus",
    "Giant viruses": "Giant Virus",
    "Protists and algae": "Protist / Alga",
    "Fungi": "Fungus",
    "Animals": "Animal",
    "Vertebrates": "Vertebrate",
    "Mammals": "Mammal",
    "Humans": "Human",
    "Insects": "Insect",
    "Plants": "Plant",
    "Plants and algae": "Plant / Alga",
    "Eukaryotes": "Eukaryote",
    "Microbes": "Microbe",
}

_KNOWN_COMPOUNDS = (
    "2-aminoadenine",
    "5-hydroxymethyluracil",
    "7-deazaadenine",
    "7-deazaguanine",
    "homocysteic acid",
    "homocysteate",
    "galactosylhydroxylysine",
    "L-histidine",
    "selenocysteine",
    "pyrrolysine",
    "queuosine",
    "diaminopurine",
    "pseudouridine",
    "methyladenosine",
    "methylcytosine",
    "hydroxymethylcytosine",
    "inosine",
    "NAD",
    "cADPR",
    "cGAMP",
    "spermidine",
    "putrescine",
    "dopamine",
    "serotonin",
    "histamine",
    "taurine",
    "glutathione",
    "heme",
    "cobalamin",
    "riboflavin",
    "thiamine",
    "biotin",
    "folate",
    "retinoic acid",
    "kynurenine",
    "ornithine",
    "citrulline",
    "saccharopine",
    "carnosine",
    "beta-alanine",
    "gamma-aminobutyric acid",
    "ubiquinone",
    "menaquinone",
    "terpene",
    "ergosterol",
    "cholesterol",
    "cardiolipin",
    "phosphatidylcholine",
    "chitin",
    "cellulose",
    "trehalose",
    "glycerol",
    "acetate",
    "butyrate",
    "propionate",
    "lactate",
    "succinate",
    "fumarate",
    "oxaloacetate",
    "melanin",
)

_GENE_EXCLUDE = frozenset(
    {
        "DNA", "RNA", "MRNA", "TRNA", "RRNA", "CDNA", "SNRNA", "MIRNA", "LNCRNA", "PCR", "ATP", "ADP",
        "AMP", "GTP", "GDP", "UTP", "CTP", "TTP", "NAD", "NADH", "NADP", "FAD", "SAM", "PAM", "ORF",
        "ORFS", "CDS", "UTR", "GAA", "GAG", "UAG", "UAA", "UGA", "AUG", "UCU", "UCC", "UUU", "UUC",
        "CCG", "CGG", "GGG", "AAA", "TTT", "CCC", "UUACC", "MHC", "CRISPR", "TALE", "ZFN", "VLR",
        "LINE", "SINE", "LTR", "MITE", "TIR", "ITS", "ETS", "GC", "AT", "KB", "MB", "GB", "BP", "NT",
        "AA", "KD", "KDA", "PH", "UV", "IR", "EM", "NMR", "MS", "LC", "ICE", "HGT", "LOH", "VGT",
        "SNP", "SNPS", "INDEL", "CNV", "RFLP", "FISH", "CHIP", "CLIP", "RIP", "ATAC", "SAGE", "CAGE",
        "SR1", "TM1", "TM2", "X11", "II", "III", "IV", "VI", "VII", "VIII", "IX", "XI", "XII",
        "HUMAN", "MOUSE", "YEAST", "FUNGI", "ALGAE", "PLANT", "VIRUS", "PHAGE", "GENES", "CELLS",
    }
)


def infer_organism_group(entry: dict[str, Any]) -> str:
    topics = [str(t).strip() for t in (entry.get("topics") or []) if str(t).strip()]
    # Prefer a concise descriptive topic near the end or matching known taxonomy labels.
    labels: list[str] = []
    for t in topics:
        if t in _HIGH_LEVEL_TOPICS:
            lbl = _HIGH_LEVEL_TOPICS[t]
            if lbl not in labels:
                labels.append(lbl)
            if len(labels) >= 2:
                break
    # Also check for parenthetical clade/species hints inside longer topic strings
    hint = ""
    _skip_topics = {
        "genetic code and translation", "modified bases", "code and translation",
        "organelles and symbiosis", "horizontal transfer", "dna modification",
        "enzymes and metabolism", "genes and rna", "dna reads", "rna reads",
        "protein databases", "mass spectra", "plants and algae",
    }
    _org_kws = (
        "bacteria", "archaea", "virus", "phage", "fungus", "alga", "protist", "ciliate", "coral",
        "shark", "whale", "bat", "bird", "moth", "fly", "spider", "beetle", "worm", "sponge",
        "plant", "fern", "moss", "human", "mammal", "fish", "frog", "lizard", "snake", "turtle",
        "jellyfish", "amoeba", "diatom", "dinoflagellate", "yeast", "mold",
    )
    for t in topics:
        tl = t.lower()
        if len(t) <= 68 and ("(" in t or " " in t) and tl not in _skip_topics and any(k in tl for k in _org_kws):
            hint = t
            break
    if labels and hint and len(hint) <= 44:
        return f"{labels[0]} ({hint})"
    if labels:
        return " / ".join(labels[:2])
    return hint[:44] if hint else "Biological (Catalog I)"


def derive_novelty_query(title: str, card_text: str, topics: list[str]) -> str:
    """Build a focused 4-7 term scholarly novelty query from real catalog metadata."""
    clean_title = strip_md(title)
    # Tokenize keeping hyphens in biological symbols (GIY-YIG, RNA-guided, Cas12f, LINC03112, 2-aminoadenine)
    raw_tokens = re.findall(r"[A-Za-z0-9][A-Za-z0-9-]*[A-Za-z0-9]|[A-Za-z0-9]+", clean_title)
    tokens: list[str] = []
    seen_low: set[str] = set()
    for tok in raw_tokens:
        low = tok.lower()
        if low in _STOPWORDS or low in seen_low:
            continue
        if len(tok) == 1 and not tok.isdigit():
            continue
        if tok.isdigit() and len(tok) < 3:
            continue
        seen_low.add(low)
        tokens.append(tok)
        if len(tokens) >= 8:
            break
    # Supplement with high-specificity entity token from card_text if title is generic
    if len(tokens) < 5 and card_text:
        for tok in re.findall(r"\b(?:[A-Z]{2,}[0-9]+[A-Za-z0-9-]*|[A-Z][a-z]+[A-Z][A-Za-z0-9]*|[a-z]{3}[A-Z][0-9]?)\b", strip_md(card_text)):
            low = tok.lower()
            if tok.upper() in _GENE_EXCLUDE or low in seen_low or low in _STOPWORDS:
                continue
            seen_low.add(low)
            tokens.append(tok)
            if len(tokens) >= 7:
                break
    return " ".join(tokens[:7]) if tokens else clean_title[:80]


def extract_auto_domain_calls(title: str, card_text: str, summary: str, topics: list[str]) -> list[dict[str, Any]]:
    """Derive targeted UniProt/MyGene/PubChem checks when clear anchors exist."""
    blob = " ".join([strip_md(title), strip_md(card_text), strip_md(summary)[:350]])
    low_blob = blob.lower()
    calls: list[dict[str, Any]] = []
    seen_endpoints: set[str] = set()

    # 1. Compound anchor -> chem.compound.profile
    for comp in _KNOWN_COMPOUNDS:
        if re.search(rf"\b{re.escape(comp.lower())}\b", low_blob):
            if comp.lower() in {"nad", "heme", "chitin", "cellulose", "melanin", "acetate", "glycerol", "lactate"}:
                continue  # skip overly generic metabolites
            calls.append(
                {
                    "endpoint": "chem.compound.profile",
                    "params": {"compound": comp, "max_assays": 5},
                    "label": f"{comp} compound profile",
                }
            )
            seen_endpoints.add("chem.compound.profile")
            break

    # 2. Clear gene / protein symbol anchor -> tu.uniprot.search (+ tu.mygene.query for human/gene symbols)
    gene_candidates: list[str] = []
    patterns = [
        r"\b(LINC\d{4,}|MIR\d+[A-Z0-9-]*|Cas\d+[a-z0-9]*|Fanzor\d*|TnpB|IscB|IsrB|ObgE|RuvC|GIY-YIG|HNH|EndA|RtcB|RecA|Rad51|Dicer|Ago\d*|Argonaute|RAG\d|piggyBac|Mariner|Polinton|Helitron|MutS|MutL|Uvr[A-D]|Pol[A-Z]|Dna[A-Z]|Rec[A-Z]|pur[A-Z]|pyr[A-Z]|his[A-Z]|ebg[A-Z]|lac[A-Z]|trp[A-Z])\b",
        r"\b([A-Z]{2,5}\d{1,5}[A-Z]?)\b",
    ]
    for pat in patterns:
        for m in re.finditer(pat, blob):
            sym = m.group(1)
            if sym.upper() in _GENE_EXCLUDE:
                continue
            if re.match(r"^(?:19|20)\d{2}$", sym):
                continue
            if sym not in gene_candidates:
                gene_candidates.append(sym)
            if len(gene_candidates) >= 2:
                break
        if gene_candidates:
            break

    if gene_candidates:
        primary = gene_candidates[0]
        calls.append(
            {
                "endpoint": "tu.uniprot.search",
                "params": {"query": primary, "size": 6},
                "label": f"UniProt {primary} anchor check",
            }
        )
        seen_endpoints.add("tu.uniprot.search")
        if re.match(r"^(?:LINC\d{4,}|[A-Z]{3,6}\d{1,4}[A-Z]?)$", primary) and any(
            t in {"Humans", "Mammals", "Vertebrates"} for t in topics
        ):
            calls.append(
                {
                    "endpoint": "tu.mygene.query",
                    "params": {"q": primary, "size": 5},
                    "label": f"MyGene {primary} annotation",
                }
            )
            seen_endpoints.add("tu.mygene.query")

    return calls[:2]


def fetch_json(url: str, timeout: int = 25, retries: int = 3) -> dict[str, Any]:
    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            last_err = exc
            if attempt + 1 < retries:
                time.sleep(1.0 * (attempt + 1))
    raise RuntimeError(f"Failed to fetch {url}: {last_err}")


def extract_page_fields(page: dict[str, Any]) -> dict[str, Any]:
    body = page.get("body") if isinstance(page.get("body"), dict) else {}
    blocks = body.get("blocks") if isinstance(body.get("blocks"), list) else []
    block_map: dict[str, str] = {}
    refs: list[dict[str, Any]] = []
    for blk in blocks:
        if not isinstance(blk, dict):
            continue
        bid = str(blk.get("id") or "")
        if bid in {"outcome", "sig", "sum", "questions"} and blk.get("markdown"):
            block_map[bid] = strip_md(str(blk["markdown"]))
        elif bid == "refs" and isinstance(blk.get("items"), list):
            refs = blk["items"][:6]
        elif bid == "refs" and blk.get("markdown"):
            block_map["refs_md"] = strip_md(str(blk["markdown"]))[:600]
    return {
        "content_sha256": page.get("content_sha256"),
        "released_at": page.get("released_at"),
        "summary": block_map.get("sum", "")[:600],
        "significance": block_map.get("sig", "")[:450],
        "outcome": block_map.get("outcome", "")[:450],
        "open_questions": block_map.get("questions", "")[:450],
        "refs_preview": refs if refs else block_map.get("refs_md", ""),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch real Anthropic Claude Conjectures catalog entries.")
    parser.add_argument("--refresh", action="store_true", help="Re-download index.json and page.json caches.")
    parser.add_argument("--all", action="store_true", help="Fetch and emit ALL 270 catalog entries (default output: catalog_all.json).")
    parser.add_argument("--concurrency", type=int, default=7, help="Concurrent page.json fetch workers (default: 7).")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    out_path = args.out or (OUT_DIR / ("catalog_all.json" if args.all else "catalog_selected.json"))
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    index_cache = OUT_DIR / "catalog_index_cache.json"
    pages_cache_path = OUT_DIR / "catalog_pages_cache.json"

    if index_cache.exists() and not args.refresh:
        catalog = json.loads(index_cache.read_text(encoding="utf-8"))
        print(f"[cache] Loaded {index_cache.name} ({len(catalog.get('conjectures', []))} entries)")
    else:
        print(f"[fetch] {INDEX_URL}")
        catalog = fetch_json(INDEX_URL, timeout=30)
        index_cache.write_text(json.dumps(catalog, indent=2) + "\n", encoding="utf-8")
        print(f"[ok] Cached {len(catalog.get('conjectures', []))} real entries from conjectures.claude.com")

    all_entries = {str(c["id"]): c for c in catalog.get("conjectures", []) if isinstance(c, dict) and "id" in c}
    section_titles: dict[str, str] = {}
    for col in catalog.get("collections", []):
        for sec in (col.get("body") or {}).get("sections", []):
            if isinstance(sec, dict) and "id" in sec:
                section_titles[str(sec["id"])] = str(sec.get("title") or sec["id"])

    pages_cache: dict[str, dict[str, Any]] = {}
    if pages_cache_path.exists() and not args.refresh:
        pages_cache = json.loads(pages_cache_path.read_text(encoding="utf-8"))

    if args.all:
        # Preserve curated 40 order first, then append all remaining entries sorted numerically by id.
        curated_order = [cid for cid in CURATED_AUDIT_SPECS if cid in all_entries]
        rest_order = sorted(
            (cid for cid in all_entries if cid not in CURATED_AUDIT_SPECS),
            key=lambda x: (0, int(x)) if x.isdigit() else (1, x),
        )
        target_ids = curated_order + rest_order
    else:
        target_ids = list(CURATED_AUDIT_SPECS.keys())
        missing_ids = [cid for cid in target_ids if cid not in all_entries]
        if missing_ids:
            raise RuntimeError(f"Curated IDs missing from live catalog: {missing_ids}")

    to_fetch = [cid for cid in target_ids if cid not in pages_cache]
    if to_fetch:
        workers = max(1, min(10, args.concurrency))
        print(f"[fetch] Fetching {len(to_fetch)} official page.json files (concurrency={workers})...")

        def _worker(cid: str) -> tuple[str, dict[str, Any]]:
            entry = all_entries[cid]
            rel_path = entry["versions"][-1]["path"]
            data_url = f"{CATALOG_BASE}/data/{rel_path}"
            page = fetch_json(data_url, timeout=25)
            return cid, {"data_url": data_url, **extract_page_fields(page)}

        done_n = 0
        failed: list[str] = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            futs = {pool.submit(_worker, cid): cid for cid in to_fetch}
            for fut in concurrent.futures.as_completed(futs):
                cid = futs[fut]
                try:
                    rcid, extracted = fut.result()
                    pages_cache[rcid] = extracted
                except Exception as exc:  # noqa: BLE001
                    failed.append(f"{cid}: {exc}")
                done_n += 1
                if done_n % 40 == 0 or done_n == len(to_fetch):
                    pages_cache_path.write_text(json.dumps(pages_cache, indent=2) + "\n", encoding="utf-8")
                    print(f"  [progress] {done_n}/{len(to_fetch)} fetched (cached={len(pages_cache)}, failed={len(failed)})", flush=True)
        if failed:
            print(f"[warn] {len(failed)} page fetches failed: {failed[:5]}")
        print(f"[ok] Cached {len(pages_cache)} page.json summaries")

    selected: list[dict[str, Any]] = []
    for cid in target_ids:
        entry = all_entries[cid]
        spec = CURATED_AUDIT_SPECS.get(cid)
        pinfo = pages_cache.get(cid, {})
        sec_id = str(entry.get("section") or "")
        card = entry.get("card") or {}
        title_clean = strip_md(str(entry.get("title") or ""))
        card_text = strip_md(str(card.get("text") or ""))
        summary_text = pinfo.get("summary") or card_text
        topics = [str(t) for t in (entry.get("topics") or [])[:16]]
        if spec:
            org_group = spec["organism_group"]
            nov_query = spec["novelty_query"]
            dom_calls = spec["domain_calls"]
            pilot_id = spec.get("pilot_id")
            curated = True
        else:
            org_group = infer_organism_group(entry)
            nov_query = derive_novelty_query(title_clean, card_text, topics)
            dom_calls = extract_auto_domain_calls(title_clean, card_text, summary_text, topics)
            pilot_id = None
            curated = False

        selected.append(
            {
                "id": f"CC-{cid}",
                "catalog_id": cid,
                "pilot_id": pilot_id,
                "curated_spec": curated,
                "version": entry.get("current_version"),
                "status": entry.get("status"),
                "section": sec_id,
                "section_title": section_titles.get(sec_id, sec_id),
                "organism_group": org_group,
                "title": title_clean,
                "short_title": strip_md(str(card.get("short") or "")),
                "card_text": card_text,
                "summary": summary_text,
                "significance": pinfo.get("significance", ""),
                "outcome": pinfo.get("outcome", ""),
                "open_questions": pinfo.get("open_questions", ""),
                "refs_preview": pinfo.get("refs_preview", []),
                "source_url": f"{CATALOG_BASE}/genome-gazing/{cid}",
                "data_url": pinfo.get("data_url") or f"{CATALOG_BASE}/data/{entry['versions'][-1]['path']}",
                "content_sha256": pinfo.get("content_sha256"),
                "released_at": pinfo.get("released_at") or entry.get("first_released_at"),
                "topics": topics[:12],
                "novelty_query": nov_query,
                "domain_calls": dom_calls,
            }
        )

    out_doc = {
        "schema_version": "toorus.conjectures_catalog.v2" if args.all else "toorus.conjectures_catalog.v1",
        "fetched_at_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
        "source_index_url": INDEX_URL,
        "catalog_revision": catalog.get("revision"),
        "catalog_total_entries": len(all_entries),
        "selected_count": len(selected),
        "entries": selected,
    }
    out_path.write_text(json.dumps(out_doc, indent=2) + "\n", encoding="utf-8")
    by_sec: dict[str, int] = {}
    for e in selected:
        by_sec[e["section"]] = by_sec.get(e["section"], 0) + 1
    with_dom = sum(1 for e in selected if e.get("domain_calls"))
    print(f"[done] Wrote {out_path} ({len(selected)} real entries / {len(all_entries)} catalog total; {with_dom} with targeted DB calls)")
    print(f"[sections] {dict(sorted(by_sec.items()))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
