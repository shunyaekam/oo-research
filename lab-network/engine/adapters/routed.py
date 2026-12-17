"""Catalog routes. The execution engine applies schema, budget and BYOK ordering."""

from . import ProviderAdapter, entry

ROUTES = {
    "data.search": (
        "Search scientific data sources and published research.",
        ("data_networks.search", "evidence.search", "research_index.topic_datasets"),
    ),
    "table.check": (
        "Verify a reported numeric value against sourced table rows.",
        ("field_checks.verify",),
    ),
    "earth.weather": ("Read archived station weather measurements.", ("noaa.station",)),
    "earth.tide": ("Read verified coastal water levels.", ("noaa.tide",)),
    "earth.satellite": (
        "Read calibration evidence, search imagery, estimate pricing or task a new capture.",
        (
            "landsat.calibration",
            "skywatch.earth.search",
            "skywatch.earth.estimate",
            "skyfi.earth.task",
        ),
    ),
    "astro.exposure": (
        "Find public optical exposures or schedule a new LCO observation.",
        ("lco.archive", "lco.telescope.observe"),
    ),
    "materials.structure": (
        "Find public materials structure records.",
        ("optimade.structures",),
    ),
    "materials.xrd": (
        "Look up a live estimate for an XRD measurement.",
        ("measurlabs.xrd.quote",),
    ),
    "quantum.run": (
        "Run a gate circuit or analog Hamiltonian program on a configured QPU.",
        (
            "ibm.quantum.run",
            "braket.rigetti.run",
            "braket.iqm.run",
            "braket.ionq.run",
            "braket.quera.run",
            "braket.aqt.run",
            "ionq.cloud.run",
            "iqm.resonance.run",
            "quantuminspire.qpu.run",
            "azure.quantum.run",
        ),
    ),
    "quantum.anneal": (
        "Sample an Ising or QUBO model on a quantum annealer.",
        ("dwave.leap.sample",),
    ),
    "quantum.photonic": (
        "Find photonic QPUs and submit optical sampling jobs.",
        ("quandela.perceval.run", "xanadu.photonic.run"),
    ),
    "radio.observe": (
        "Find receivers, inspect archived observations, or acquire radio data.",
        (
            "satnogs.stations.list",
            "satnogs.observations.list",
            "satnogs.observation.schedule",
            "kiwisdr.stations.list",
            "kiwisdr.spectrum.capture",
        ),
    ),
    "astro.observe": (
        "Find and request robotic telescope observations.",
        (
            "skynet.telescope.observe",
            "microobservatory.telescope.request",
            "itelescope.session.plan",
            "itelescope.observe.quote",
            "telescopelive.observation.request",
        ),
    ),
    "earth.task": (
        "Request optical or radar satellite imagery under a provider account.",
        ("up42.satellite.task", "umbra.sar.task", "planet.skysat.task"),
    ),
    "wetlab.run": (
        "Find automated lab services and submit supported calibration runs.",
        (
            "strateos.run.submit",
            "culture.bioreactor.run",
            "arctoris.assay.submit",
            "opentrons.protocol.submit",
            "litmus.experiment.submit",
        ),
    ),
    "bio.synthesize": (
        "Find provider-managed synthesis intake and sequencing consultations.",
        ("twist.dna.order", "idt.oligo.order", "plasmidsaurus.sequencing.order"),
    ),
    "chem.synthesize": (
        "Find provider-managed compound catalogs and synthesis intake.",
        ("enamine.compound.order",),
    ),
    "physics.hardware": (
        "Find and use supported remote physics experiments and hardware networks.",
        (
            "ripeatlas.probes.list",
            "ripeatlas.measurement.run",
            "labsland.experiment.run",
            "visir.circuit.measure",
            "powder.rf.experiment",
        ),
    ),
    "corefacility.request": (
        "Request university core facility or synchrotron material measurements.",
        (
            "ilab.core.request",
            "testxchange.rfq.submit",
            "aps11bm.xrd.mailin",
            "diamond.beamline.mailin",
        ),
    ),
    "lab.find": (
        "Find facilities, providers, measurement services or stocked optics.",
        (
            "directory.labs",
            "directory.facilities",
            "directory.measurements",
            "physicalvalidation.labs.search",
            "scientist.suppliers.search",
            "stock_optics.catalog",
        ),
    ),
    "specimen.order": (
        "Find specimens and supplier carts or prepare an inbox RFQ.",
        ("direct.mailin.catalog", "smithsonian.specimens", "partner.inbox.rfq"),
    ),
    "particle.search": (
        "Search published particle physics data.",
        ("cern.opendata.search",),
    ),
    "protein.structure": (
        "Find experimental protein structure summaries.",
        ("pdbe.structure.summary",),
    ),
    "chemistry.properties": (
        "Look up molecular properties for a named compound.",
        ("pubchem.compound.properties",),
    ),
    "exoplanet.query": (
        "Query cataloged exoplanet and host-star parameters.",
        ("nasa.exoplanets.query",),
    ),
    "geophysics.earthquakes": (
        "Read cataloged earthquake events.",
        ("usgs.earthquakes.query",),
    ),
    "ocean.marine": (
        "Read current model estimates of ocean conditions.",
        ("openmeteo.marine.current",),
    ),
    "clinical.trials": (
        "Search registered clinical studies.",
        ("clinicaltrials.studies.search",),
    ),
    "repositories.global": (
        "Find research data repositories worldwide.",
        ("re3data.repositories.search",),
    ),
    "facilities.global": (
        "Find active research facilities worldwide.",
        ("ror.facilities.search",),
    ),
    "facilities.search": (
        "Search Toorus lab directories, measurement stations and ROR together.",
        ("facility_registry.search",),
    ),
    "facilities.rfq": (
        "Stage a multi-facility request for quote for review and supplier handoff.",
        ("facility_registry.rfq",),
    ),
    "astro.gaia": (
        "Query ESA Gaia DR3/DR4 astrometry and photometry via TAP.",
        ("gaia.tap.query",),
    ),
    "astro.mast": (
        "Search NASA MAST archives (TESS, JWST, HST, Kepler, Roman).",
        ("mast.archive.search",),
    ),
    "astro.wise": (
        "Query NASA IRSA AllWISE infrared photometry and mid-IR excess.",
        ("irsa.wise.query",),
    ),
    "astro.ephemeris": (
        "Compute NASA JPL Horizons solar-system ephemerides.",
        ("jpl.horizons.ephemeris",),
    ),
    "astro.neocp": (
        "List unconfirmed Near-Earth Objects on the Minor Planet Center NEOCP.",
        ("mpc.neocp.list",),
    ),
    "spectroscopy.lines": (
        "Check wavelength spikes against NIST Atomic Spectra Database lines.",
        ("nist.asd.lines",),
    ),
    "astro.falsify": (
        "Run a multi-archive astronomy falsification battery (Gaia + WISE + MAST + NIST).",
        ("astro.falsify.target",),
    ),
    "earth.lidar": (
        "Search downloadable USGS 3DEP LiDAR elevation products.",
        ("usgs.lidar.search",),
    ),
    "earth.exclusion": (
        "Check OpenStreetMap Overpass for modern buildings, roads, or farms.",
        ("osm.overpass.exclude",),
    ),
    "earth.archaeology": (
        "Screen candidate coordinates with USGS 3DEP LiDAR and OSM exclusion.",
        ("earth.archaeology.screen",),
    ),
    "bio.geo": (
        "Search NCBI GEO/SRA functional genomics datasets and metadata.",
        ("ncbi.geo.search",),
    ),
    "literature.audit": (
        "Audit open scholarly metadata, citations, retractions, and OA links via OpenAlex.",
        ("openalex.works.search",),
    ),
    "bio.taxonomy": (
        "Check prokaryotic novelty and taxonomy against GTDB.",
        ("gtdb.taxon.lookup",),
    ),
    "astro.simbad": (
        "Resolve astronomical targets against CDS SIMBAD for canonical IDs and object type.",
        ("simbad.object.resolve",),
    ),
    "astro.vizier": (
        "Cone-search any of 26,000+ CDS VizieR catalogs and return normalized JSON.",
        ("vizier.catalog.query",),
    ),
    "astro.fits": (
        "Reduce a public FITS frame server-side into header, background RMS, peak SNR, and bright centroids.",
        ("astro.fits.reduce",),
    ),
    "chem.bioassay": (
        "Query EBI ChEMBL experimental bioassays and summarize potency statistics.",
        ("chembl.bioassay.search",),
    ),
}


def build_routed(adapters):
    concrete = {
        item["id"]: item for adapter in adapters for item in adapter.catalog_entries()
    }
    operations = []
    for capability, (description, targets) in ROUTES.items():
        schemas = []
        for target in targets:
            candidate = concrete[target]
            if candidate["capability"] != capability or candidate["kind"] == "routed":
                raise ValueError(f"{target} is not a concrete {capability} provider.")
            schema = {
                key: value
                for key, value in candidate["input_schema"].items()
                if key != "$schema"
            }
            if schema not in schemas:
                schemas.append(schema)
        schema = schemas[0] if len(schemas) == 1 else {"anyOf": schemas}
        if capability == "specimen.order":
            mode = "quote"
            metadata = {
                "routes": list(targets),
                "rfq": concrete["partner.inbox.rfq"]["metadata"]["rfq"],
            }
        else:
            modes = {concrete[t]["mode"] for t in targets}
            mode = next(
                mode for mode in ("metered", "free", "byok", "quote") if mode in modes
            )
            metadata = {"routes": list(targets)}
        route = entry(
            f"toorus.{capability}",
            "Toorus",
            capability,
            schema,
            description,
            kind="routed",
            mode=mode,
            price=max(concrete[t]["price_micro"] for t in targets),
            evidence="routed",
            metadata=metadata,
        )
        operations.append((route, _execute))
    return ProviderAdapter("routed", operations)


def _execute(_params, _context):
    raise RuntimeError(
        "Routed calls must be dispatched through the Toorus execution engine."
    )
