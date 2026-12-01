DOMAIN_TERMS: dict[str, list[str]] = {
    "ai_ml": [
        "artificial intelligence", "machine learning", "deep learning", "neural network",
        "artificial neural network", "convolutional neural network", "recurrent neural network",
        "transformer architecture", "large language model", "LLM", "generative AI",
        "foundation model", "multimodal AI", "explainable AI", "XAI", "gradient descent",
        "stochastic gradient descent", "backpropagation", "forward propagation", "overfitting",
        "underfitting", "hyperparameter", "hyperparameter tuning", "learning rate",
        "batch size", "loss function", "cost function", "activation function", "ReLU",
        "Leaky ReLU", "sigmoid", "tanh", "softmax", "attention mechanism", "self-attention",
        "multi-head attention", "positional encoding", "embedding", "vector embedding",
        "tokenization", "subword tokenization", "fine-tuning", "LoRA", "QLoRA",
        "quantization", "model pruning", "knowledge distillation", "RAG",
        "retrieval-augmented generation", "vector database", "semantic search", "cosine similarity",
        "inference", "zero-shot learning", "few-shot learning", "prompt engineering",
        "chain-of-thought", "hallucination", "training data", "validation set", "test set",
        "cross-validation", "k-fold cross-validation", "confusion matrix", "F1 score",
        "ROC curve", "AUC", "precision-recall", "random forest", "decision tree",
        "gradient boosting", "XGBoost", "LightGBM", "support vector machine", "SVM",
        "logistic regression", "linear regression", "naive Bayes", "k-means clustering",
        "DBSCAN", "hierarchical clustering", "principal component analysis", "PCA",
        "dimensionality reduction", "feature engineering", "feature extraction",
        "reinforcement learning", "Q-learning", "Markov decision process", "policy gradient",
        "computer vision", "object detection", "image segmentation", "YOLO",
        "optical character recognition", "OCR", "natural language processing", "NLP",
        "named entity recognition", "sentiment analysis", "speech recognition", "ASR",
        "text-to-speech", "TTS", "MLOps", "model drift", "data drift", "PyTorch",
        "TensorFlow", "Scikit-learn", "Hugging Face", "ONNX", "CUDA", "tensor",
    ],
    "computer_science": [
        "algorithm", "data structure", "time complexity", "space complexity", "Big O notation",
        "asymptotic complexity", "hash map", "hash table", "hash collision", "linked list",
        "doubly linked list", "binary tree", "binary search tree", "AVL tree", "red-black tree",
        "B-tree", "trie", "min-heap", "max-heap", "priority queue", "adjacency matrix",
        "adjacency list", "directed acyclic graph", "DAG", "depth-first search", "DFS",
        "breadth-first search", "BFS", "Dijkstra algorithm", "Bellman-Ford", "dynamic programming",
        "memoization", "tabulation", "recursion", "backtracking", "greedy algorithm",
        "divide and conquer", "sliding window", "two pointers", "binary search", "merge sort",
        "quick sort", "heap sort", "topological sort", "bit manipulation", "operating system",
        "kernel", "system call", "context switching", "process scheduling", "round robin",
        "multithreading", "concurrency", "parallelism", "mutex", "semaphore", "deadlock",
        "race condition", "virtual memory", "paging", "segmentation", "cache hit", "cache miss",
        "compiler", "interpreter", "lexical analysis", "syntax tree", "abstract syntax tree",
        "garbage collection", "memory leak", "pointer", "object-oriented programming", "OOP",
        "encapsulation", "polymorphism", "inheritance", "abstraction", "design pattern",
        "singleton pattern", "factory pattern", "observer pattern", "SOLID principles",
    ],
    "system_design": [
        "system design", "system designs", "distributed systems", "microservices",
        "monolithic architecture", "event-driven architecture", "serverless", "load balancer",
        "load balancing", "API gateway", "reverse proxy", "forward proxy", "caching",
        "cache invalidation", "write-through cache", "write-back cache", "CDN",
        "content delivery network", "rate limiting", "throttling", "sharding",
        "database partitioning", "replication", "master-slave replication",
        "multi-master replication", "horizontal scaling", "vertical scaling", "auto scaling",
        "high availability", "fault tolerance", "disaster recovery", "latency", "throughput",
        "CAP theorem", "eventual consistency", "strong consistency", "message queue", "pub-sub",
        "Apache Kafka", "RabbitMQ", "Redis", "consensus algorithm", "Raft", "Paxos",
        "circuit breaker", "idempotency", "webhook", "long polling", "WebSocket", "gRPC",
        "REST API", "GraphQL", "backend", "frontend", "full-stack", "endpoint", "middleware",
        "CORS", "JSON", "YAML", "Protobuf", "relational database", "RDBMS", "NoSQL",
        "PostgreSQL", "MongoDB", "MySQL", "ACID properties", "database transaction", "indexing",
        "B-tree index", "primary key", "foreign key", "normalization", "denormalization",
        "schema migration", "ORM", "SQLAlchemy", "FastAPI", "React", "TypeScript",
        "JavaScript", "Node.js", "Docker", "Dockerfile", "containerization", "Kubernetes",
        "pod", "Helm", "CI/CD", "continuous integration", "continuous deployment", "Terraform",
        "infrastructure as code", "cloud computing", "AWS", "Azure", "GCP", "observability",
        "Prometheus", "Grafana", "OpenTelemetry", "site reliability engineering", "SRE",
    ],
    "cybersecurity": [
        "cybersecurity", "information security", "cryptography", "symmetric encryption",
        "asymmetric encryption", "public key infrastructure", "PKI", "RSA", "AES", "SHA-256",
        "hashing", "digital signature", "SSL", "TLS", "HTTPS", "end-to-end encryption",
        "zero-trust architecture", "authentication", "authorization", "multi-factor authentication",
        "MFA", "OAuth", "OpenID Connect", "JWT", "JSON Web Token", "single sign-on", "SSO",
        "role-based access control", "RBAC", "SQL injection", "cross-site scripting", "XSS",
        "CSRF", "DDoS attack", "man-in-the-middle attack", "phishing", "ransomware",
        "malware", "zero-day vulnerability", "penetration testing", "VAPT", "firewall",
        "web application firewall", "WAF", "IDS", "IPS", "SIEM", "SOC", "VPN", "SSH",
        "OSI model", "TCP/IP", "UDP", "IP address", "IPv4", "IPv6", "subnet mask", "CIDR",
        "DNS", "DHCP", "ARP", "BGP", "OSPF", "MAC address", "VLAN", "NAT", "router",
        "network switch", "packet switching", "bandwidth", "jitter", "packet loss",
    ],
    "electronics_vlsi": [
        "embedded systems", "microcontroller", "microprocessor", "system on chip", "SoC",
        "FPGA", "ASIC", "VLSI", "CMOS", "MOSFET", "BJT", "semiconductor", "wafer fabrication",
        "photolithography", "Verilog", "VHDL", "SystemVerilog", "RTL design", "logic synthesis",
        "static timing analysis", "clock tree synthesis", "flip-flop", "multiplexer",
        "combinational logic", "sequential logic", "finite state machine", "FSM", "ALU",
        "instruction set architecture", "RISC-V", "ARM Cortex", "pipelining", "interrupt",
        "ISR", "DMA", "direct memory access", "PWM", "pulse width modulation", "ADC",
        "DAC", "UART", "SPI", "I2C", "CAN bus", "USB protocol", "RTOS",
        "real-time operating system", "watchdog timer", "firmware", "bootloader",
        "PCB design", "schematic capture", "oscilloscope", "logic analyzer", "multimeter",
        "digital signal processing", "DSP", "Fourier transform", "FFT", "Nyquist rate",
        "low-pass filter", "high-pass filter", "band-pass filter", "operational amplifier",
        "op-amp", "Internet of Things", "IoT", "MQTT", "edge computing",
    ],
    "electrical": [
        "power system", "three-phase power", "alternating current", "direct current",
        "transformer", "step-up transformer", "step-down transformer", "induction motor",
        "synchronous motor", "brushless DC motor", "BLDC", "servo motor", "stepper motor",
        "armature", "stator", "rotor", "commutator", "power factor", "reactive power",
        "apparent power", "harmonic distortion", "THD", "inverter", "rectifier",
        "chopper circuit", "IGBT", "thyristor", "SCR", "buck converter", "boost converter",
        "smart grid", "microgrid", "substation", "switchgear", "circuit breaker",
        "relay protection", "transmission line", "load flow analysis", "fault analysis",
        "SCADA", "PLC", "programmable logic controller", "control system", "PID controller",
        "transfer function", "Bode plot", "Nyquist plot", "root locus", "state-space model",
        "photovoltaic cell", "MPPT", "maximum power point tracking", "battery management system", "BMS",
    ],
    "mechanical_robotics": [
        "thermodynamics", "entropy", "enthalpy", "Carnot cycle", "Rankine cycle",
        "Otto cycle", "Diesel cycle", "heat exchanger", "convection", "conduction",
        "radiation heat transfer", "fluid mechanics", "Reynolds number", "Bernoulli principle",
        "Navier-Stokes equations", "laminar flow", "turbulent flow", "boundary layer",
        "computational fluid dynamics", "CFD", "finite element analysis", "FEA",
        "CAD", "CAM", "CNC machining", "additive manufacturing", "3D printing",
        "kinematics", "inverse kinematics", "forward kinematics", "dynamics", "torque",
        "moment of inertia", "stress-strain curve", "Young modulus", "tensile strength",
        "fatigue failure", "fracture mechanics", "tribology", "gearbox", "camshaft",
        "crankshaft", "pneumatics", "hydraulics", "actuator", "end effector",
        "degrees of freedom", "DOF", "SLAM", "LiDAR", "odometry", "Kalman filter",
        "path planning", "autonomous vehicle", "mechatronics", "digital twin",
    ],
    "civil": [
        "structural engineering", "reinforced cement concrete", "RCC", "prestressed concrete",
        "structural steel", "bending moment", "shear force", "torsion", "deflection",
        "buckling", "load-bearing", "dead load", "live load", "seismic load", "wind load",
        "foundation engineering", "pile foundation", "raft foundation", "soil mechanics",
        "geotechnical engineering", "bearing capacity", "consolidation", "permeability",
        "hydraulics", "hydrology", "watershed", "stormwater drainage", "wastewater treatment",
        "environmental engineering", "surveying", "total station", "GIS", "remote sensing",
        "building information modeling", "BIM", "AutoCAD", "STAAD Pro", "ETABS",
        "transportation engineering", "pavement design", "bitumen", "concrete mix design",
        "curing", "formwork", "retaining wall", "cantilever beam", "truss",
    ],
    "healthcare": [
        "clinical trial", "pathophysiology", "pharmacology", "pharmacokinetics",
        "pharmacodynamics", "bioavailability", "contraindication", "comorbidity",
        "differential diagnosis", "prognosis", "biomarker", "epidemiology", "etiology",
        "oncology", "cardiology", "neurology", "immunology", "endocrinology",
        "electrocardiogram", "ECG", "EEG", "MRI", "CT scan", "ultrasound", "biopsy",
        "histopathology", "hematology", "genomics", "proteomics", "CRISPR", "gene editing",
        "PCR", "polymerase chain reaction", "ELISA", "monoclonal antibody", "antigen",
        "pathogen", "antibiotic resistance", "sepsis", "hypertension", "myocardial infarction",
        "arrhythmia", "ischemia", "anesthesia", "ventilator", "telemedicine",
        "electronic health record", "EHR", "HIPAA", "DICOM", "bioinformatics",
    ],
    "finance_law": [
        "macroeconomics", "microeconomics", "gross domestic product", "GDP", "inflation",
        "deflation", "monetary policy", "fiscal policy", "repo rate", "quantitative easing",
        "liquidity", "solvency", "balance sheet", "income statement", "cash flow statement",
        "EBITDA", "return on investment", "ROI", "net present value", "NPV",
        "internal rate of return", "IRR", "working capital", "amortization", "depreciation",
        "equity", "venture capital", "angel investor", "IPO", "market capitalization",
        "derivatives", "futures contract", "options trading", "hedging", "arbitrage",
        "FinTech", "blockchain", "smart contract", "KYC", "anti-money laundering", "AML",
        "intellectual property", "patent", "trademark", "copyright", "trade secret",
        "prior art", "patent infringement", "non-disclosure agreement", "NDA",
        "licensing agreement", "indemnity", "arbitration", "jurisdiction", "tort",
        "fiduciary duty", "due diligence", "compliance", "GDPR", "DPDP Act",
    ],
}

TECH_GROUPS = {"ai_ml", "computer_science", "system_design", "cybersecurity", "electronics_vlsi"}


def get_preserved_terms_for_domain(domain_slug: str | None) -> dict[str, str]:
    slug = (domain_slug or "").lower().strip()
    selected_keys: list[str] = []

    if any(k in slug for k in ("tech", "computer", "software", "ai", "data", "system", "cyber")):
        selected_keys.extend(TECH_GROUPS)
    elif any(k in slug for k in ("elec", "vlsi", "embed", "power")):
        selected_keys.extend(["electronics_vlsi", "electrical", "computer_science"])
    elif any(k in slug for k in ("mech", "robot", "auto")):
        selected_keys.extend(["mechanical_robotics", "electronics_vlsi"])
    elif any(k in slug for k in ("civil", "struct")):
        selected_keys.append("civil")
    elif any(k in slug for k in ("health", "med", "bio")):
        selected_keys.append("healthcare")
    elif any(k in slug for k in ("fin", "law", "legal", "ip", "business")):
        selected_keys.append("finance_law")
    else:
        selected_keys.extend(DOMAIN_TERMS.keys())

    merged: dict[str, str] = {}
    for key in selected_keys:
        for term in DOMAIN_TERMS.get(key, []):
            merged[term.lower()] = term
    return merged
