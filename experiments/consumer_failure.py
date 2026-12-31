import pika
import time
import os
from datetime import datetime

RABBITMQ_HOST = os.getenv("RABBITMQ_HOST", "localhost")
RABBITMQ_PORT = int(os.getenv("RABBITMQ_PORT", "5672"))

RABBITMQ_USER = os.getenv("RABBITMQ_USER", "shelter_board")
RABBITMQ_PASSWORD = os.getenv("RABBITMQ_PASSWORD", "shelter123")

CHECK_INTERVAL = 3


def log(message):
    timestamp = datetime.now().strftime("%H:%M:%S")
    print(f"[{timestamp}] {message}")


def connect_rabbitmq():
    try:
        credentials = pika.PlainCredentials(
            RABBITMQ_USER,
            RABBITMQ_PASSWORD
        )

        parameters = pika.ConnectionParameters(
            host=RABBITMQ_HOST,
            port=RABBITMQ_PORT,
            credentials=credentials,
            heartbeat=30,
            socket_timeout=3,
            blocked_connection_timeout=10
        )

        connection = pika.BlockingConnection(parameters)

        return connection

    except (pika.exceptions.AMQPError, OSError) as e:
        print(f"Connection failed: {e}")
        return None


def test_consumer_recovery():

    log("Starting RabbitMQ Consumer Failure Test")

    broker_was_down = False

    while True:

        connection = connect_rabbitmq()

        if connection is None:

            log("RabbitMQ is DOWN")

            broker_was_down = True

        else:

            log("RabbitMQ is UP")

            if broker_was_down:

                log("RabbitMQ RECOVERED successfully!")

                broker_was_down = False

            connection.close()

        time.sleep(CHECK_INTERVAL)


if __name__ == "__main__":

    try:
        test_consumer_recovery()

    except KeyboardInterrupt:
        log("Test stopped")