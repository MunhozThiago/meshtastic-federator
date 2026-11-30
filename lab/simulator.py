import argparse
import time
import paho.mqtt.client as mqtt
from meshtastic.protobuf import mqtt_pb2

parser = argparse.ArgumentParser(); parser.add_argument('--broker', required=True); parser.add_argument('--origin', required=True); args = parser.parse_args()
client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id='sim-' + args.origin)
while True:
    try:
        client.connect(args.broker, 1883, 60); break
    except Exception as exc:
        print('waiting for broker', args.broker, exc, flush=True); time.sleep(2)
client.loop_start(); packet_id = 1000 if args.origin == 'galicia' else 2000
while True:
    envelope = mqtt_pb2.ServiceEnvelope(channel_id='Iberia', gateway_id='!sim' + args.origin[:4])
    envelope.packet.id = packet_id
    envelope.packet.decoded.portnum = 1
    envelope.packet.decoded.payload = ('hello from ' + args.origin + ' #' + str(packet_id)).encode()
    topic = 'msh/EU_868/2/e/Iberia/!sim' + args.origin[:4]
    client.publish(topic, envelope.SerializeToString(), qos=0, retain=False)
    print('published', args.origin, packet_id, flush=True)
    packet_id += 1; time.sleep(5 if args.origin == 'galicia' else 7)
