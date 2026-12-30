# Environment image for LydiaSyftPlus and the benchmark scripts. The `runtime`
# stage holds the dependencies only (compilers, flex/bison, graphviz, CUDD,
# MONA, python3); the code is bound in from the checkout at run time
# (apptainer exec --bind $PWD ...) and built there with cmake.
FROM fedora:45 AS runtime

ENV LANG=C.UTF-8
ENV LC_ALL=C.UTF-8
ENV PYTHONDONTWRITEBYTECODE=1

RUN dnf install -y gcc-c++ make cmake git flex libfl-devel bison graphviz-devel \
        autoconf automake libtool python3 diffutils which && dnf clean all

# CUDD and MONA, pinned to the versions used for the experiments; both
# installed into /usr/local, the default CUDD_ROOT and MONA_ROOT. MONA's
# make install misses headers that Lydia includes, so they are copied by hand
# (as in the README).
ARG CUDD_COMMIT=5b9f842720ef25a7c3b150fffb37c91f367d1048
ARG MONA_COMMIT=v1.4-19.dev0
RUN git clone https://github.com/KavrakiLab/cudd.git /tmp/cudd && cd /tmp/cudd \
    && git checkout $CUDD_COMMIT && autoreconf -f -i \
    && ./configure --enable-silent-rules --enable-obj --enable-dddmp --prefix=/usr/local \
    && make -j4 DOXYGEN=true && make install DOXYGEN=true && rm -rf /tmp/cudd
RUN git clone https://github.com/whitemech/MONA.git /tmp/mona && cd /tmp/mona \
    && git checkout $MONA_COMMIT && autoreconf -f -i \
    && ./configure --prefix=/usr/local \
    && make -j4 && make install \
    && mkdir -p /usr/local/include/mona \
    && cp Mem/mem.h Mem/gnuc.h Mem/dlmalloc.h BDD/bdd_external.h BDD/bdd_dump.h \
          BDD/bdd_internal.h BDD/bdd.h BDD/hash.h DFA/dfa.h GTA/gta.h config.h \
          /usr/local/include/mona \
    && rm -rf /tmp/mona
