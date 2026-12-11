---
title: AWS IoT Core provisioning, part 2: fleet provisioning by claim
theme: iiot
section: devices
type: teardown
date: 2023-05-09
summary: Every device ships with the same claim certificate and swaps it for its own identity on first boot. Here is the whole flow, the AWS pieces it needs, and how to stop one leaked claim from becoming a fleet of fake devices.
tags: AWS IoT Core, fleet provisioning, provisioning templates, Lambda, X.509, security
---
In [part 1](../aws-iot-core-provisioning-part-1-how-a-device-gets-its-identity/) I mapped out the six ways a device can get its identity in AWS IoT Core. This part goes through the one I reach for when the factory cannot give every device its own certificate: **fleet provisioning by claim**.

The idea is simple. Every device ships with the same *claim* certificate. That certificate can do almost nothing, except ask AWS IoT for a real identity. On first boot, the device uses it once, gets its own certificate, and never uses the claim again.

## The pieces on the AWS side

- **The claim certificate and its policy.** The policy allows only the provisioning topics, nothing else.
- **A provisioning template.** It says what to create for a new device: a thing, an activated certificate, and the policy that device will use from then on.
- **An IAM role** that lets AWS IoT create those resources on your behalf.
- **A pre-provisioning hook** (optional, but I always add one). A Lambda function that sees each request and can say no.

A minimal template:

```json
{
  "Parameters": {
    "SerialNumber": { "Type": "String" },
    "AWS::IoT::Certificate::Id": { "Type": "String" }
  },
  "Resources": {
    "thing": {
      "Type": "AWS::IoT::Thing",
      "Properties": { "ThingName": { "Fn::Join": ["", ["pump-", { "Ref": "SerialNumber" }]] } }
    },
    "certificate": {
      "Type": "AWS::IoT::Certificate",
      "Properties": { "CertificateId": { "Ref": "AWS::IoT::Certificate::Id" }, "Status": "Active" }
    },
    "policy": {
      "Type": "AWS::IoT::Policy",
      "Properties": { "PolicyName": "DevicePolicy" }
    }
  }
}
```

## The flow on the device

All of it happens over MQTT, connected with the claim certificate.

**1. Get a certificate.** The device has two options:

- Publish to `$aws/certificates/create/json`. AWS makes a new key and certificate and sends both back.
- Publish a certificate signing request to `$aws/certificates/create-from-csr/json`. The device makes its own key and AWS only signs it.

I use the second. The private key is born on the device and never crosses the network.

Either way, the answer on the `/accepted` topic includes the certificate and a **certificate ownership token**, a short-lived proof that this connection asked for this certificate.

**2. Register it.** The device publishes to `$aws/provisioning-templates/<template>/provision/json` with the token and its own details:

```json
{
  "certificateOwnershipToken": "...",
  "parameters": { "SerialNumber": "A1B2C3" }
}
```

AWS IoT runs the pre-provisioning hook, then the template. The answer names the new thing.

**3. Switch.** The device stores its new certificate safely, disconnects, and connects again with it. From now on it is `pump-A1B2C3`, with its own policy.

Subscribe to the `/accepted` and `/rejected` topics for each step *before* publishing, or the answer can arrive before anyone is listening.

## Stopping a leaked claim

The weak point is obvious: every device carries the same claim. If someone pulls it out of one device, they can ask for as many identities as they like. Four defences, used together:

- **Check every request in the hook.** Compare the serial number with a list of devices you actually built, and refuse anything else. Mark each serial as used, so it cannot be provisioned twice.
- **Keep the claim policy tiny.** Only the provisioning topics, for only this template.
- **Tie names to identity.** Make the device policy use `${iot:Connection.Thing.ThingName}`, so a device can only publish under its own name. That needs the client ID to match the thing name.
- **Watch the rate.** A burst of provisioning requests at 3 a.m. is not a factory. Alert on it, and be ready to replace the claim certificate.

## When it fits

Fleet provisioning by claim fits devices that cannot get a unique certificate on the production line, and that will first boot somewhere with an internet connection and nobody around. If an installer with a phone is present at setup, the trusted user variant, covered later in the series, avoids shipping a shared secret at all.

## Things to remember

- Let the device make its own key. If AWS sends a private key over the network, that is one more place it can leak.
- The claim certificate is a shared secret, so treat it like one. Give it the smallest policy you can, and plan for the day it gets out.
- The pre-provisioning hook is where you really decide who gets in. Without it, anyone holding the claim does.
- Subscribe to the answer topics before you publish. It sounds obvious, and it is still an easy one to miss.
