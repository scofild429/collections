---
title: "III-B Docker"
cssclasses: [reading-index]
---

Install Docker and run your first containers, then write a Dockerfile and follow an image through build, tagging and push. The last note builds one image for both Intel and ARM hosts.

- **[[docker-engine-setup-and-usage_en|III-B-01 Docker Engine]]** — Choose between Docker's APT repository and the Snap, install Docker on Ubuntu, run and clean up containers, and make GPUs available to them. Check [[linux-firewall-ufw-and-firewalld_en#4. Docker bypasses UFW|IV-F-02 how published ports interact with UFW]] on the host.
- **[[docker-images-and-dockerfiles_en|III-B-02 Docker Images]]** — Read an image name and the main Dockerfile instructions. Build, tag and push an image, then try a multi-stage build. Later you can run the image in a [[infrastructure/kubernetes/index|III-C Kubernetes Pod]].
- **[[docker-multi-platform-images_en|III-B-03 Multi-Arch Images]]** — See how one tag serves Intel and ARM hosts, inspect or force a platform and build an image for several platforms with buildx. Why the platforms differ is in [[systems/cpu-architecture/index|VII-I CPU architecture]].
