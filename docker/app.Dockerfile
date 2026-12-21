ARG BUILD_IMAGE=maven:3.9.16-eclipse-temurin-21-noble
ARG RUNTIME_IMAGE=eclipse-temurin:21-jre-jammy
FROM ${BUILD_IMAGE} AS build
WORKDIR /workspace
COPY pom.xml ./
COPY frontend ./frontend
COPY src ./src
RUN mvn -B -ntp clean package

FROM ${RUNTIME_IMAGE}
WORKDIR /app
COPY --from=build /workspace/target/model-tester-1.0-SNAPSHOT.jar ./
COPY --from=build /workspace/target/lib ./lib
COPY --from=build /workspace/target/config ./config
COPY --from=build /workspace/src/main/resources/static ./config/static
COPY docker/start-app.sh /usr/local/bin/model-tester-start
RUN chmod 755 /usr/local/bin/model-tester-start \
    && mkdir /data && touch /data/.model-tester-volume && chown -R 10001:10001 /data && chmod 750 /data
USER 10001:10001
WORKDIR /data
ENTRYPOINT ["/usr/local/bin/model-tester-start"]
