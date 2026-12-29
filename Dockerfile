FROM intersystemsdc/iris-community:2026.1
WORKDIR /home/irisowner/since
COPY --chown=irisowner:irisowner . .
# iris.init tells the image that first-start setup is done; without it this tag stops right after start.
RUN iris start IRIS quietly \
 && iris session IRIS < iris.script \
 && test -s /usr/irissys/mgr/since/index.json \
 && iris stop IRIS quietly \
 && date > /usr/irissys/iris.init
