# Local policy-only skeleton. Browser containers require separate sandbox review.
FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml requirements.lock LICENSE ./
COPY packages ./packages
COPY benchmark/fixtures/policy.txt ./benchmark/fixtures/policy.txt
RUN pip install --no-cache-dir -r requirements.lock && pip install --no-cache-dir --no-deps .
USER 10001:10001
ENTRYPOINT ["privacyfidelity"]
CMD ["policy", "--file", "benchmark/fixtures/policy.txt", "--output", "/tmp/policy.json"]
