---
title: "RDMA over Ethernet"
---

Follow one remote memory write from an application to a peer over RoCEv2. Then connect packet fields and congestion signals to the settings on each host and switch.

1. [[rdma-roce-overview_en|RDMA and RoCE Overview]] — the example values all notes share, which layer does what, and one RDMA WRITE followed end to end.

## Endpoints

What the application asks for and what goes on the wire, whatever the switches do.

1. [[rdma-programming-model_en|The RDMA Programming Model]] — verbs, queue pairs, memory registration and completions, and when an operation is really done.
2. [[roce-protocol-and-packet-format_en|RoCE Protocol and Packet Format]] — how RDMA runs over UDP/IP, a RoCEv2 packet field by field, and how it compares with InfiniBand and iWARP.

## Congestion and practice

Endpoints and network working together, then the real configuration.

1. [[roce-congestion-control_en|RoCE Congestion Control]] — ECN, CNP and DCQCN slow the senders down; PFC is the emergency brake.
2. [[roce-configuration-and-troubleshooting_en|Configuration, Bring-up and Troubleshooting]] — the settings that must agree on hosts and switches, the order to test them, and where to look when something fails.

## Related

See [[networking/data-center/ethernet-fabrics/index|Ethernet fabrics]] for switch behavior and [[hpc-openmp-and-mpi_en|OpenMP and MPI]] for a workload that spans nodes.
