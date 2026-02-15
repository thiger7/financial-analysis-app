import * as cdk from 'aws-cdk-lib';
import * as acm from 'aws-cdk-lib/aws-certificatemanager';
import * as route53 from 'aws-cdk-lib/aws-route53';
import { Construct } from 'constructs';

export class CertificateStack extends cdk.Stack {
  public readonly certificate: acm.ICertificate;

  constructor(scope: Construct, id: string, props?: cdk.StackProps) {
    super(scope, id, props);

    const hostedZone = route53.HostedZone.fromHostedZoneAttributes(this, 'SharedZone', {
      hostedZoneId: 'Z01875012Q5WSLEJKH5KJ',
      zoneName: 'thiger7.com',
    });

    this.certificate = new acm.Certificate(this, 'FinanceCertificate', {
      domainName: 'finance.thiger7.com',
      validation: acm.CertificateValidation.fromDns(hostedZone),
    });
  }
}
