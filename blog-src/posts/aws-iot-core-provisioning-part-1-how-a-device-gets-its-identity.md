---
title: AWS IoT Core provisioning, part 1: how a device gets its identity
theme: iiot
section: devices
type: teardown
date: 2023-03-22
summary: Before a device can send a single reading to AWS IoT Core, it needs a certificate, a policy and a name. There are six ways to get there. This post maps them out and shows which one fits which kind of fleet.
tags: AWS IoT Core, provisioning, X.509, fleet provisioning, JITP, security
---
A new device in a box knows nothing. It does not know which account it belongs to, what it is called, or what it is allowed to do. Before it can send its first reading to AWS IoT Core, three things have to exist:

- **A certificate**, with a private key that only the device holds. This is how the device proves who it is.
- **A policy** attached to that certificate. This says which topics it may publish and subscribe to.
- **A thing** in the registry, usually. This is the device's name and record on the AWS side.

Provisioning is how those three get created and tied together. AWS offers several ways to do it, and the right one depends on a single question: **who can be trusted to vouch for the device, and when?**

This is part 1 of a series. Here I map out all the methods side by side. The later parts go through them one at a time.

## The six methods

**1. One device at a time.** You create a certificate and key in the console or with the CLI, attach a policy, create a thing, and copy the files onto the device. It is the simplest way to learn and a poor way to build a product, because the private key was made somewhere other than the device and then moved.

**2. Bulk registration.** You give AWS a provisioning template and a file in S3 with one line per device, and it registers them all in one task. It suits a factory that already knows every device's details before shipping.

**3. Just-in-time provisioning (JITP).** You register your own certificate authority (CA) with AWS IoT and attach a provisioning template to it. Each device ships with a certificate signed by your CA. The first time a device connects, AWS sees a certificate it has never met, checks that your CA signed it, and creates the thing, activates the certificate and attaches the policy from the template. That first connection is dropped, so the device has to reconnect.

**4. Just-in-time registration (JITR).** Like JITP, but instead of a template, AWS registers the certificate as pending and announces it on a special topic. Your own code, usually a Lambda function, decides whether to activate it and what to create. More work, but you get to run any check you like.

**5. Fleet provisioning by claim.** Every device ships with the same *claim* certificate, which can do almost nothing except ask for a real identity. On first boot, the device asks AWS IoT over MQTT for a new certificate, then asks a provisioning template to register it. A pre-provisioning hook, a Lambda function, can check the request (for example, against a list of serial numbers) before AWS says yes. The device then reconnects with its own certificate.

**6. Fleet provisioning by trusted user.** An installer with an app and AWS credentials asks for a temporary claim certificate that only lasts a few minutes, and hands it to the device during setup. From there the flow is the same as method 5.

## Side by side

| Method | Who makes the device key | Needs your own CA | Best fit |
|---|---|---|---|
| One at a time | You, then copy it over | No | Learning, a handful of devices |
| Bulk registration | Factory or you | Optional | A known batch, registered before shipping |
| JITP | The factory, signed by your CA | Yes | Large fleets with a secure manufacturing line |
| JITR | The factory, signed by your CA | Yes | Same, when activation needs your own checks |
| Fleet by claim | The device, on first boot | No | Devices that cannot get a unique key in the factory |
| Fleet by trusted user | The device, during setup | No | Devices set up on site by an installer with a phone |

## What I look for when choosing

**Where is the private key born?** The best answer is on the device, and it never leaves. With fleet provisioning, the device can send a certificate signing request, so AWS signs a key it never sees. With JITP and JITR, that depends on how the factory makes the key.

**What does a stolen device give away?** With a claim certificate, every device ships the same secret. Keep its policy as narrow as possible, check each request in a pre-provisioning hook, and be ready to replace the claim if it leaks. With a CA-signed certificate per device, a stolen device gives away one identity, which you can revoke.

**Who is around at first boot?** A factory line, an installer with a phone, or nobody at all? That decides between bulk, trusted user and claim.

**Do you run a CA?** JITP and JITR need one, and running a CA well is real work: protecting its key, rotating it, revoking certificates. If you do not want that job, fleet provisioning lets AWS issue the certificates.

## Questions to answer before you pick

1. Can each device get its own key and certificate in the factory?
2. Who, or what, is present when the device first powers on?
3. What should happen to a device that is stolen or cloned?
4. Will you run your own CA, or let AWS issue the certificates?

Most fleets land on JITP when the factory can do the work, and on fleet provisioning when it cannot. Part 2 goes through fleet provisioning by claim from start to finish.
