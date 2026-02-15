#!/usr/bin/env node
import * as cdk from 'aws-cdk-lib';
import { FinancialApiStack } from '../lib/cdk-stack';
import { CertificateStack } from '../lib/certificate-stack';

const app = new cdk.App();

const account = process.env.CDK_DEFAULT_ACCOUNT;

// ACM証明書スタック（us-east-1 — CloudFront用）
const certStack = new CertificateStack(app, 'FinancialCertificateStack', {
  env: { account, region: 'us-east-1' },
  crossRegionReferences: true,
});

// メインスタック（ap-northeast-1）
new FinancialApiStack(app, 'FinancialApiStack', {
  env: { account, region: 'ap-northeast-1' },
  crossRegionReferences: true,
  certificate: certStack.certificate,
});
