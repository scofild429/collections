---
title: "RDMA and RoCE"
---

# RDMA and RoCE

How one server writes directly into another server's memory over Ethernet, and what the network must do to keep that fast. The notes cover RoCEv2 on NVIDIA ConnectX NICs and build on the Ethernet and IP basics in [[Network/index|Networking]]. Every note below links to its Chinese version at the top.

中文：从 [[RDMA_RoCE_Overview_ZH|RDMA 与 RoCE 总览]] 开始；每篇笔记顶部都有中文版链接。

Start with [[RDMA_RoCE_Overview_EN|RDMA and RoCE Overview]]: the example values all notes share, which layer does what, and one RDMA WRITE followed end to end.

## Endpoints

What the application asks for and what goes on the wire, whatever the switches do.

1. [[RDMA_Programming_Model_EN|The RDMA Programming Model]]: verbs, queue pairs, memory registration and completions, and when an operation is really done.
2. [[RoCE_Protocol_and_Packet_Format_EN|RoCE Protocol and Packet Format]]: how RDMA runs over UDP/IP, a RoCEv2 packet field by field, and how it compares with InfiniBand and iWARP.

## Network

The switches in between. Nothing here is specific to RDMA; RoCE traffic is only the example.

1. [[Ethernet_Switch_Internals_EN|Inside an Ethernet Switch]]: one switch's pipeline, QoS classes, buffers and schedulers.
2. [[Data_Center_Fabric_EN|Data Center Fabric]]: many switches together: leaf-spine, ECMP, oversubscription and incast.

## Congestion and practice

Endpoints and network working together, then the real configuration.

1. [[RoCE_Congestion_Control_EN|RoCE Congestion Control]]: ECN, CNP and DCQCN slow the senders down; PFC is the emergency brake.
2. [[RoCE_Configuration_and_Troubleshooting_EN|Configuration, Bring-up and Troubleshooting]]: the settings that must agree on hosts and switches, the order to test them, and where to look when something fails.
