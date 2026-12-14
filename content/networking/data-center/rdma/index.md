---
title: "IV.K.00 RDMA over Ethernet"
cssclasses: [reading-index]
---

Follow one remote memory write from an application to a peer over RoCEv2. Then connect packet fields and congestion signals to the settings on each host and switch.

- **[[rdma-roce-overview_en|IV.K.01 RDMA and RoCE Overview]]** — Follow one RDMA WRITE from end to end using the shared example values and identify the work each layer does.
- **[IV.K.02 RDMA network diagram (SVG)](rdma_network_a3.svg)** — Trace an RDMA write through the endpoints and switches. Review [[networking/data-center/ethernet-fabrics/index|IV.J.00 Ethernet fabrics]] for switch behavior.
- **[[rdma-programming-model_en|IV.K.03 The RDMA Programming Model]]** — Connect verbs to queue pairs, memory registration and completions. Check when the operation is complete. See [[hpc-openmp-and-mpi_en|II.C.01 OpenMP and MPI]] for a workload that spans nodes.
- **[[roce-protocol-and-packet-format_en|IV.K.04 RoCE Protocol and Packet Format]]** — Read a RoCEv2 packet field by field. Compare RDMA over UDP/IP with InfiniBand and iWARP.
- **[[roce-congestion-control_en|IV.K.05 RoCE Congestion Control]]** — Trace how ECN, CNP and DCQCN slow senders and when PFC pauses traffic.
- **[[roce-configuration-and-troubleshooting_en|IV.K.06 Configuration, Bring-up and Troubleshooting]]** — Match host and switch settings, test them in order and locate the first failure.
- **[[rdma_network_a3.pdf|IV.K.07 RDMA network diagram (PDF)]]** — Keep the A3 reference with the packet and congestion settings during bring-up.
