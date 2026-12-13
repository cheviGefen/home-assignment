FROM jenkins/jenkins:2.580.3-lts-jdk21

# Docker CLI + buildx, so pipelines can build and push images
# through the host's Docker engine (/var/run/docker.sock).
COPY --from=docker:29.10.2-cli /usr/local/bin/docker /usr/local/bin/docker
COPY --from=docker:29.10.2-cli /usr/local/libexec/docker/cli-plugins/docker-buildx /usr/local/libexec/docker/cli-plugins/docker-buildx

RUN jenkins-plugin-cli --plugins job-dsl workflow-aggregator git credentials-binding
