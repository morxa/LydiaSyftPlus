# Build the apptainer environment image: Dockerfile (runtime stage) -> podman
# -> docker-archive -> .sif. Rebuild only when the dependencies change; the
# code is bound in at run time. Run from this directory: make
SIF = ../agent-assumptions_env.sif

$(SIF): env.def agent-assumptions_env.tar
	apptainer build -F $@ env.def

agent-assumptions_env.tar: Dockerfile
	podman build --pull --target=runtime -t agent-assumptions_env .
	rm -f $@
	podman save -o $@ agent-assumptions_env

.PHONY: agent-assumptions_env.tar
