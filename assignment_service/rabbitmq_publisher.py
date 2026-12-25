import json
import os


def publish_message(message: dict) -> None:
    """Publish one durable message and wait for RabbitMQ publisher confirmation."""
    import pika

    credentials = pika.PlainCredentials(
        os.getenv("RABBITMQ_USER", "shelter_board"),
        os.getenv("RABBITMQ_PASSWORD", "shelter123"),
    )
    parameters = pika.ConnectionParameters(
        host=os.getenv("RABBITMQ_HOST", "localhost"),
        port=int(os.getenv("RABBITMQ_PORT", "5672")),
        credentials=credentials,
        heartbeat=30,
        blocked_connection_timeout=10,
        connection_attempts=1,
        socket_timeout=5,
    )

    connection = pika.BlockingConnection(parameters)
    try:
        channel = connection.channel()
        queue_name = os.getenv("RABBITMQ_QUEUE", "shelter_events")
        channel.queue_declare(queue=queue_name, durable=True)
        channel.confirm_delivery()

        confirmed = channel.basic_publish(
            exchange="",
            routing_key=queue_name,
            body=json.dumps(message, ensure_ascii=False, default=str),
            properties=pika.BasicProperties(
                content_type="application/json",
                delivery_mode=2,
            ),
            mandatory=True,
        )
        if confirmed is False:
            raise RuntimeError("RabbitMQ did not confirm the message")
    finally:
        if connection.is_open:
            connection.close()
