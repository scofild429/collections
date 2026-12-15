---
title: "III-B Docker"
cssclasses: [reading-index]
---

Start with a Dockerfile and follow an image through build, tagging and push. The Engine notes cover the host setup and the commands for running containers locally. The last note builds one image for both Intel and ARM hosts.

- **[[docker-images-and-dockerfiles_en|III-B-01 Docker Images]]** — Read an image name and the main Dockerfile instructions. Build, tag and push an image, then try a multi-stage build.
- **[[docker-engine-setup-and-usage_en|III-B-02 Docker Engine]]** — Choose between Docker's APT repository and the Snap, install Docker on Ubuntu, run and clean up containers, and make GPUs available to them. Check [[linux-firewall-ufw-and-firewalld_en#4. Docker bypasses UFW|IV-H-02 how published ports interact with UFW]] on the host. Then run the image in a [[infrastructure/kubernetes/index|III-C Kubernetes Pod]].
- **[[docker-multi-platform-images_en|III-B-03 Multi-Arch Images]]** — See how one tag serves Intel and ARM hosts, inspect or force a platform and build an image for several platforms with buildx. Why the platforms differ is in [[systems/cpu-architecture/index|VII-I CPU architecture]].
