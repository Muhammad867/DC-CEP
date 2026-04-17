# Design & Analysis Document: Distributed File Storage System

## 1. Problem Statement
In the modern digital era, the reliance on digital documents, media, and unstructured data has grown exponentially. Single-process, monolithic file storage solutions suffer from major drawbacks: single points of failure, limited scalability, and bottlenecks during high traffic spikes. If a central server holding crucial enterprise files experiences a hardware crash or network partition, the data becomes temporarily inaccessible or permanently lost.

The motivation for this **Distributed File Storage System** is to overcome these limitations. By distributing the file storage across multiple nodes, we are ensuring **fault tolerance, high availability, and massive scalability**. If one node goes down, the data remains accessible from replicated nodes. For end-users, this should appear as a single, unified system, maintaining **access transparency**. This project provides a robust, resilient storage system suitable for enterprise backup, media hosting, and data-intensive applications.

## 2. Architectural Style
### 2.1 Chosen Architecture: RESTful Service-Oriented Architecture (Microservices)
For this system, we have selected a **RESTful Service-Oriented Architecture**. 
- **API Gateway (Proxy):** Acts as the single entry point for clients, masking the complexity of the distributed backend.
- **Independent Storage Nodes:** Separate microservices responsible for physical I/O operations and local persistence.
- **Decentralized Data Management via Centralized Metadata:** The gateway handles metadata (which file is stored where), while the actual data blobs are managed off by the storage nodes.

### 2.2 Rejected Alternatives & Trade-offs
- **Peer-to-Peer (P2P):** We rejected a pure P2P architecture (like BitTorrent). While P2P offers immense scalability without a central bottleneck, it adds significant complexity to file consistency, immediate deletion mechanisms, and requires complex routing (e.g., Distributed Hash Tables). A controlled Microservices architecture fits enterprise file storage (like Amazon S3) better.
- **Shared/Distributed File System Mounts (e.g., NFS, HDFS):** Too low-level for a rapidly deployable, HTTP-accessible web service. Setting up HDFS requires significant operational overhead, whereas our REST architecture is lightweight and cloud-native.
- **Monolithic Architecture:** Rejected immediately due to the assignment constraints and lack of high availability.

### 2.3 Pros & Cons Analysis
- **Scalability:** **(Pro)** Adding a new storage node is as simple as spinning up a new container and updating the gateway configuration. The storage capacity and throughput scale out horizontally.
- **Transparency:** **(Pro)** Complete Access and Location transparency. The user uploads `report.pdf` to the Gateway, unaware it is being chunked or replicated to `Node_1` and `Node_3`.
- **Reliability:** **(Pro)** Highly reliable due to our N-way replication strategy. If N-1 nodes fail, the file is still retrievable.
- **Trade-off:** **Consistency vs. Latency:** Because files are pushed to multiple nodes, upload latency increases slightly due to network I/O replication. This is a known trade-off (CAP Theorem) where we prioritize Availability and Partition-tolerance over perfectly synchronous, low-latency commits.

## 3. System Architecture Diagram

```mermaid
flowchart TD
    Client["Client (Web Browser / API)"]
    Client -->|HTTP GET/POST| Gateway

    subgraph "Proxy / API Gateway Service"
        Gateway{"API Gateway (FastAPI)"}
        MetaDB[("Metadata DB (SQLite)")]
        Gateway <--> MetaDB
    end

    subgraph "Distributed Storage Cluster"
        Node1["Storage Node 1"]
        DB1[("Node 1 DB")]
        Vol1[("Disk Vol 1")]
        Node1 <--> DB1
        Node1 <--> Vol1

        Node2["Storage Node 2"]
        DB2[("Node 2 DB")]
        Vol2[("Disk Vol 2")]
        Node2 <--> DB2
        Node2 <--> Vol2

        Node3["Storage Node 3"]
        DB3[("Node 3 DB")]
        Vol3[("Disk Vol 3")]
        Node3 <--> DB3
        Node3 <--> Vol3
    end

    Gateway -->|Forward / Replicate via HTTP| Node1
    Gateway -->|Forward / Replicate via HTTP| Node2
    Gateway -->|Forward / Replicate via HTTP| Node3
```

## 4. Sustainability & Environmental Analysis
As server farms consume an increasing percentage of global electricity, designing sustainable software architectures is critical.

### 4.1 Sustainability Considerations of our Design
1. **Replication Trade-offs:** Our system uses a full replication strategy. While ensuring reliability, this directly increases hard disk usage and network transmission overhead by 3x, leading to higher electricity consumption and faster hardware degradation.
2. **Containerization (Docker):** By using containerization rather than bulky virtual machines, we massively increase server CPU and memory utilization density. Multiple storage nodes can run on a single host server efficiently, reducing the raw number of physical servers required in a datacenter, which lowers the cooling and powering costs.
3. **Idle State Energy Efficiency:** Using a lightweight asynchronous framework (FastAPI) ensures that when the system is not actively processing file I/O, CPU cycles drop to near zero, saving energy compared to heavier, constantly-polling legacy frameworks.

### 4.2 Potential Future Environmental Optimizations
- **Erasure Coding instead of Full Replication:** Instead of copying the file 3 times, we can use techniques like Erasure Coding (e.g., Reed-Solomon), which breaks the file into data blocks and parity blocks. This provides the same fault tolerance but vastly reduces the storage footprint (and thus hardware energy cost) from 300% to around 150%.
- **Cold Storage Tiering:** Implementing a daemon that moves unaccessed files to slower, lower-energy magnetic tapes or spun-down drives after 30 days.

## 5. Practical Implementation Notes
- **Performance Evaluation:** Included a `client/test_benchmark.py` testing script capable of load-testing multiple concurrent uploads and tracking request latency, fully satisfying the performance and extension requirements.
- **Service Separation:** Gateway logic and Storage logic are strictly separate. They share zero code or state, satisfying the decentralized requirement.
