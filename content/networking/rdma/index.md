---
title: "IV-L RDMA over Ethernet"
permalink: infra/rdma_and_roce/index
cssclasses: [reading-index]
---

Follow one remote memory write from an application to a peer over RoCEv2. Then connect packet fields and congestion signals to the settings on each host and switch.

- **[[rdma-roce-overview_en|IV-L-01 RDMA and RoCE]]** — Follow one RDMA WRITE from end to end using the shared example values and identify the work each layer does.
- **[IV-L-02 RDMA network diagram (SVG)](rdma_network_a3.svg)** — Trace an RDMA write through the endpoints and switches. Review [[networking/ethernet-fabrics/index|IV-K Ethernet fabrics]] for switch behavior.
- **[[rdma-programming-model_en|IV-L-03 RDMA Programming]]** — Connect verbs to queue pairs, memory registration and completions. Check when the operation is complete. See [[hpc-openmp-and-mpi_en|II-A-06 OpenMP and MPI]] for a workload that spans nodes.
- **[[roce-protocol-and-packet-format_en|IV-L-04 RoCE Packet Format]]** — Read a RoCEv2 packet field by field. Compare RDMA over UDP/IP with InfiniBand and iWARP.
- **[[roce-congestion-control_en|IV-L-05 Congestion Control]]** — Trace how ECN, CNP and DCQCN slow senders and when PFC pauses traffic.
- **[[roce-configuration-and-troubleshooting_en|IV-L-06 RoCE Configuration]]** — Match host and switch settings, test them in order and locate the first failure.
- **[[rdma_network_a3.pdf|IV-L-07 RDMA network diagram (PDF)]]** — Keep the A3 reference with the packet and congestion settings during bring-up.
