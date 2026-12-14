---
title: "III-B Docker"
cssclasses: [reading-index]
---

Start with a Dockerfile and follow an image through build, tagging and push. The Engine notes cover the host setup and the commands for running containers locally.

- **[[docker-images-and-dockerfiles_en|III-B-01 Docker Images]]** — Read an image name and the main Dockerfile instructions. Build, tag and push an image, then try a multi-stage build.
- **[[docker-engine-setup-and-usage_en|III-B-02 Docker Engine]]** — Install Docker on Ubuntu, run and clean up containers, and make GPUs available to them. Check [[linux-firewall-ufw-and-firewalld_en#4. Docker bypasses UFW|IV-H-02 how published ports interact with UFW]] on the host. Then run the image in a [[infrastructure/kubernetes/index|III-C Kubernetes Pod]].
