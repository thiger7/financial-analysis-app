import * as cdk from 'aws-cdk-lib';
import * as lambda from 'aws-cdk-lib/aws-lambda';
import * as lambdaEventSources from 'aws-cdk-lib/aws-lambda-event-sources';
import * as iam from 'aws-cdk-lib/aws-iam';
import * as apigatewayv2 from 'aws-cdk-lib/aws-apigatewayv2';
import * as integrations from 'aws-cdk-lib/aws-apigatewayv2-integrations';
import * as ssm from 'aws-cdk-lib/aws-ssm';
import * as s3 from 'aws-cdk-lib/aws-s3';
import * as s3Notifications from 'aws-cdk-lib/aws-s3-notifications';
import * as cloudfront from 'aws-cdk-lib/aws-cloudfront';
import * as origins from 'aws-cdk-lib/aws-cloudfront-origins';
import * as events from 'aws-cdk-lib/aws-events';
import * as targets from 'aws-cdk-lib/aws-events-targets';
import * as sqs from 'aws-cdk-lib/aws-sqs';
import * as cognito from 'aws-cdk-lib/aws-cognito';
import * as route53 from 'aws-cdk-lib/aws-route53';
import * as route53Targets from 'aws-cdk-lib/aws-route53-targets';
import * as acm from 'aws-cdk-lib/aws-certificatemanager';
import { Construct } from 'constructs';

interface FinancialApiStackProps extends cdk.StackProps {
  certificate: acm.ICertificate;
}

export class FinancialApiStack extends cdk.Stack {
  constructor(scope: Construct, id: string, props: FinancialApiStackProps) {
    super(scope, id, props);

    // Lambda関数1: 企業データ取得
    const companyDataFunction = new lambda.Function(this, 'CompanyDataFunction', {
      runtime: lambda.Runtime.PYTHON_3_13,
      handler: 'handler.lambda_handler',
      code: lambda.Code.fromAsset('../src/company-data'),
      functionName: 'company_data_function',
      timeout: cdk.Duration.seconds(30),
      environment: {
        DYNAMODB_TABLE: 'company-earnings',
        GEMINI_API_KEY_PARAM: '/financial-api/gemini-api-key'
      }
    });

    // Lambda関数2: 企業検索
    const companySearchFunction = new lambda.Function(this, 'CompanySearchFunction', {
      runtime: lambda.Runtime.PYTHON_3_13,
      handler: 'handler.lambda_handler',
      code: lambda.Code.fromAsset('../src/company-search'),
      functionName: 'company_search_function',
      timeout: cdk.Duration.seconds(30),
      environment: {
        DYNAMODB_TABLE: 'company-earnings',
        GEMINI_API_KEY_PARAM: '/financial-api/gemini-api-key'
      }
    });

    // Lambda関数3: AI企業分析（タイムアウト延長）
    const companyAnalysisFunction = new lambda.Function(this, 'CompanyAnalysisFunction', {
      runtime: lambda.Runtime.PYTHON_3_13,
      handler: 'handler.lambda_handler',
      code: lambda.Code.fromAsset('../src/company-analysis'),
      functionName: 'company_analysis_function',
      timeout: cdk.Duration.seconds(60),
      environment: {
        DYNAMODB_TABLE: 'company-earnings',
        GEMINI_API_KEY_PARAM: '/financial-api/gemini-api-key'
      }
    });

    // DynamoDB読み取り・書き込み権限をLambda関数に付与
    const dynamoDbPolicy = new iam.PolicyStatement({
      effect: iam.Effect.ALLOW,
      actions: [
        'dynamodb:Scan',
        'dynamodb:GetItem',
        'dynamodb:Query',
        'dynamodb:UpdateItem',
        'dynamodb:PutItem'
      ],
      resources: [
        'arn:aws:dynamodb:*:*:table/company-earnings'
      ]
    });

    companyDataFunction.addToRolePolicy(dynamoDbPolicy);
    companySearchFunction.addToRolePolicy(dynamoDbPolicy);
    companyAnalysisFunction.addToRolePolicy(dynamoDbPolicy);

    // SSM Parameter Store読み取り権限
    const ssmPolicy = new iam.PolicyStatement({
      effect: iam.Effect.ALLOW,
      actions: [
        'ssm:GetParameter'
      ],
      resources: [
        'arn:aws:ssm:*:*:parameter/financial-api/gemini-api-key'
      ]
    });

    companyDataFunction.addToRolePolicy(ssmPolicy);
    companySearchFunction.addToRolePolicy(ssmPolicy);
    companyAnalysisFunction.addToRolePolicy(ssmPolicy);

    // HTTP API の追加
    const httpApi = new apigatewayv2.HttpApi(this, 'FinancialHttpApi', {
      apiName: 'financial-api',
      corsPreflight: {
        allowOrigins: ['*'],
        allowMethods: [apigatewayv2.CorsHttpMethod.GET],
        allowHeaders: ['*'],
      },
    });

    // GET /company/{name} エンドポイント
    const companyDataIntegration = new integrations.HttpLambdaIntegration('CompanyDataIntegration', companyDataFunction);
    httpApi.addRoutes({
      path: '/company/{name}',
      methods: [apigatewayv2.HttpMethod.GET],
      integration: companyDataIntegration,
    });

    // GET /company-by-code/{securityCode} エンドポイント
    httpApi.addRoutes({
      path: '/company-by-code/{securityCode}',
      methods: [apigatewayv2.HttpMethod.GET],
      integration: companyDataIntegration,
    });

    // GET /search エンドポイント
    const companySearchIntegration = new integrations.HttpLambdaIntegration('CompanySearchIntegration', companySearchFunction);
    httpApi.addRoutes({
      path: '/search',
      methods: [apigatewayv2.HttpMethod.GET],
      integration: companySearchIntegration,
    });

    // GET /analysis/{name} エンドポイント
    const companyAnalysisIntegration = new integrations.HttpLambdaIntegration('CompanyAnalysisIntegration', companyAnalysisFunction);
    httpApi.addRoutes({
      path: '/analysis/{name}',
      methods: [apigatewayv2.HttpMethod.GET],
      integration: companyAnalysisIntegration,
    });

    // 既存のRoute53ホストゾーンを参照
    const hostedZone = route53.HostedZone.fromHostedZoneAttributes(this, 'SharedZone', {
      hostedZoneId: 'Z01875012Q5WSLEJKH5KJ',
      zoneName: 'thiger7.com',
    });

    // 既存のS3バケットを参照
    const websiteBucket = s3.Bucket.fromBucketName(this, 'WebsiteBucket', 'financial-dashboard-host');

    // CloudFrontディストリビューション
    const distribution = new cloudfront.Distribution(this, 'WebsiteDistribution', {
      defaultBehavior: {
        origin: new origins.HttpOrigin('financial-dashboard-host.s3-website-ap-northeast-1.amazonaws.com', {
          protocolPolicy: cloudfront.OriginProtocolPolicy.HTTP_ONLY,
        }),
        viewerProtocolPolicy: cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
        allowedMethods: cloudfront.AllowedMethods.ALLOW_GET_HEAD,
        cachedMethods: cloudfront.CachedMethods.CACHE_GET_HEAD,
        cachePolicy: cloudfront.CachePolicy.CACHING_OPTIMIZED,
      },
      domainNames: ['finance.thiger7.com'],
      certificate: props.certificate,
      defaultRootObject: 'index.html',
      errorResponses: [
        {
          httpStatus: 404,
          responseHttpStatus: 200,
          responsePagePath: '/index.html',
          ttl: cdk.Duration.minutes(30),
        },
        {
          httpStatus: 403,
          responseHttpStatus: 200,
          responsePagePath: '/index.html',
          ttl: cdk.Duration.minutes(30),
        },
      ],
    });

    // Route53 Aレコード（CloudFrontへのAlias）
    new route53.ARecord(this, 'FinanceRecord', {
      zone: hostedZone,
      recordName: 'finance',
      target: route53.RecordTarget.fromAlias(new route53Targets.CloudFrontTarget(distribution)),
    });

    // SQSキュー（デッドレターキューとメインキュー）
    const deadLetterQueue = new sqs.Queue(this, 'DataCollectionDLQ', {
      queueName: 'financial-data-collection-dlq',
      retentionPeriod: cdk.Duration.days(14),
    });

    const dataCollectionQueue = new sqs.Queue(this, 'DataCollectionQueue', {
      queueName: 'financial-data-collection-queue',
      visibilityTimeout: cdk.Duration.seconds(30), // 30秒に短縮（処理時間約4秒 + バッファ）
      deadLetterQueue: {
        queue: deadLetterQueue,
        maxReceiveCount: 3
      }
    });

    // ZIP解凍処理用のSQSキュー
    const zipExtractionDLQ = new sqs.Queue(this, 'ZipExtractionDLQ', {
      queueName: 'financial-zip-extraction-dlq',
      retentionPeriod: cdk.Duration.days(14),
    });

    const zipExtractionQueue = new sqs.Queue(this, 'ZipExtractionQueue', {
      queueName: 'financial-zip-extraction-queue',
      visibilityTimeout: cdk.Duration.seconds(360), // Lambda timeout (5分) + バッファ (1分)
      deadLetterQueue: {
        queue: zipExtractionDLQ,
        maxReceiveCount: 3
      }
    });

    // XBRL解析処理用のSQSキュー
    const xbrlParserDLQ = new sqs.Queue(this, 'XbrlParserDLQ', {
      queueName: 'financial-xbrl-parser-dlq',
      retentionPeriod: cdk.Duration.days(14),
    });

    const xbrlParserQueue = new sqs.Queue(this, 'XbrlParserQueue', {
      queueName: 'financial-xbrl-parser-queue',
      visibilityTimeout: cdk.Duration.seconds(180), // XBRL解析用に3分
      deadLetterQueue: {
        queue: xbrlParserDLQ,
        maxReceiveCount: 3
      }
    });

    // データ収集Lambda関数
    const dataCollectionFunction = new lambda.Function(this, 'DataCollectionFunction', {
      runtime: lambda.Runtime.PYTHON_3_13,
      handler: 'handler.lambda_handler',
      code: lambda.Code.fromAsset('../src/data-collection'),
      functionName: 'data_collection_function',
      timeout: cdk.Duration.minutes(15),
      environment: {
        DYNAMODB_TABLE: 'company-earnings',
        SQS_QUEUE_URL: dataCollectionQueue.queueUrl,
        S3_BUCKET: 'financial-dashboard-host',
        EDINET_API_KEY_PARAM: '/financial-api/edinet-api-key'
      }
    });

    // SQSキューアクセス権限
    dataCollectionQueue.grantSendMessages(dataCollectionFunction);
    dataCollectionQueue.grantConsumeMessages(dataCollectionFunction);
    
    // S3アクセス権限
    const s3Policy = new iam.PolicyStatement({
      effect: iam.Effect.ALLOW,
      actions: [
        's3:GetObject',
        's3:PutObject',
        's3:ListBucket'
      ],
      resources: [
        'arn:aws:s3:::financial-dashboard-host',
        'arn:aws:s3:::financial-dashboard-host/*'
      ]
    });
    
    dataCollectionFunction.addToRolePolicy(s3Policy);
    dataCollectionFunction.addToRolePolicy(dynamoDbPolicy);

    // EDINET APIキー用のSSM権限
    const edinetSsmPolicy = new iam.PolicyStatement({
      effect: iam.Effect.ALLOW,
      actions: [
        'ssm:GetParameter'
      ],
      resources: [
        'arn:aws:ssm:*:*:parameter/financial-api/edinet-api-key'
      ]
    });
    
    dataCollectionFunction.addToRolePolicy(edinetSsmPolicy);

    // ZIP解凍Lambda関数
    const zipExtractionFunction = new lambda.Function(this, 'ZipExtractionFunction', {
      runtime: lambda.Runtime.PYTHON_3_13,
      handler: 'handler.lambda_handler',
      code: lambda.Code.fromAsset('../src/zip-extractor'),
      functionName: 'zip_extraction_function',
      timeout: cdk.Duration.minutes(5), // ZIP解凍用に5分
      environment: {
        S3_BUCKET: 'financial-dashboard-host'
      }
    });

    // ZIP解凍Lambda関数にS3とSQS権限を付与
    zipExtractionFunction.addToRolePolicy(s3Policy);
    zipExtractionQueue.grantSendMessages(zipExtractionFunction);
    zipExtractionQueue.grantConsumeMessages(zipExtractionFunction);

    // SQSをZIP解凍Lambda関数のトリガーとして設定
    zipExtractionFunction.addEventSource(new lambdaEventSources.SqsEventSource(zipExtractionQueue, {
      batchSize: 1,
      maxBatchingWindow: cdk.Duration.seconds(0)
    }));

    // XBRL解析Lambda関数
    const xbrlParserFunction = new lambda.Function(this, 'XbrlParserFunction', {
      runtime: lambda.Runtime.PYTHON_3_13,
      handler: 'handler.lambda_handler',
      code: lambda.Code.fromAsset('../src/xbrl-parser'),
      functionName: 'xbrl_parser_function',
      timeout: cdk.Duration.minutes(2), // XBRL解析用に2分
      environment: {
        DYNAMODB_TABLE: 'company-earnings',
        S3_BUCKET: 'financial-dashboard-host'
      }
    });

    // XBRL解析Lambda関数にS3、DynamoDB、SQS権限を付与
    xbrlParserFunction.addToRolePolicy(s3Policy);
    xbrlParserFunction.addToRolePolicy(dynamoDbPolicy);
    xbrlParserQueue.grantSendMessages(xbrlParserFunction);
    xbrlParserQueue.grantConsumeMessages(xbrlParserFunction);

    // SQSをXBRL解析Lambda関数のトリガーとして設定
    xbrlParserFunction.addEventSource(new lambdaEventSources.SqsEventSource(xbrlParserQueue, {
      batchSize: 1,
      maxBatchingWindow: cdk.Duration.seconds(0)
    }));

    // S3イベント通知設定（ZIPファイル作成時にSQSに通知）
    websiteBucket.addEventNotification(
      s3.EventType.OBJECT_CREATED,
      new s3Notifications.SqsDestination(zipExtractionQueue),
      { prefix: 'raw-zip/', suffix: '.zip' }
    );

    // S3イベント通知設定（XBRLファイル作成時にSQSに通知）
    websiteBucket.addEventNotification(
      s3.EventType.OBJECT_CREATED,
      new s3Notifications.SqsDestination(xbrlParserQueue),
      { prefix: 'xbrl-files/', suffix: '.xbrl' }
    );

    // EventBridge月次スケジュール（毎月1日午前2時）
    const monthlyRule = new events.Rule(this, 'MonthlyDataCollection', {
      ruleName: 'financial-data-monthly-collection',
      description: '月次財務データ収集（毎月1日午前2時実行）',
      schedule: events.Schedule.cron({
        minute: '0',
        hour: '2',
        day: '1',
        month: '*',
        year: '*'
      })
    });

    // EventBridgeターゲット
    monthlyRule.addTarget(new targets.LambdaFunction(dataCollectionFunction, {
      event: events.RuleTargetInput.fromObject({
        action: 'monthly_collection',
        filing_year: new Date().getFullYear().toString()
      })
    }));

    // SQSをLambda関数のトリガーとして設定
    dataCollectionFunction.addEventSource(new lambdaEventSources.SqsEventSource(dataCollectionQueue, {
      batchSize: 1, // 1つずつ処理
      maxBatchingWindow: cdk.Duration.seconds(0)
    }));

    // Cognito User Pool
    const userPool = new cognito.UserPool(this, 'FinancialAppUserPool', {
      userPoolName: 'financial-app-users',
      selfSignUpEnabled: true,
      signInAliases: {
        email: true,
      },
      autoVerify: {
        email: true,
      },
      standardAttributes: {
        email: {
          required: true,
          mutable: true,
        },
      },
      passwordPolicy: {
        minLength: 8,
        requireLowercase: true,
        requireUppercase: true,
        requireDigits: true,
      },
      accountRecovery: cognito.AccountRecovery.EMAIL_ONLY,
      removalPolicy: cdk.RemovalPolicy.DESTROY, // 開発用
    });

    // Cognito User Pool Domain
    const userPoolDomain = new cognito.UserPoolDomain(this, 'FinancialAppUserPoolDomain', {
      userPool,
      cognitoDomain: {
        domainPrefix: 'financial-app-auth', // ユニークなプレフィックス
      },
    });

    // Cognito User Pool Client
    const userPoolClient = new cognito.UserPoolClient(this, 'FinancialAppUserPoolClient', {
      userPool,
      userPoolClientName: 'financial-app-client',
      authFlows: {
        userSrp: true,
        userPassword: true,
      },
      generateSecret: false, // SPAでは不要
      refreshTokenValidity: cdk.Duration.days(30),
      accessTokenValidity: cdk.Duration.hours(1),
      idTokenValidity: cdk.Duration.hours(1),
      oAuth: {
        flows: {
          authorizationCodeGrant: true,
        },
        scopes: [
          cognito.OAuthScope.OPENID,
          cognito.OAuthScope.EMAIL,
          cognito.OAuthScope.PROFILE,
        ],
        callbackUrls: ['https://finance.thiger7.com'],
        logoutUrls: ['https://finance.thiger7.com'],
      },
    });

    // アウトプット
    new cdk.CfnOutput(this, 'ApiUrl', {
      value: httpApi.url || '',
      description: 'Financial API Gateway URL',
    });

    new cdk.CfnOutput(this, 'CloudFrontUrl', {
      value: `https://${distribution.distributionDomainName}`,
      description: 'CloudFront Distribution URL (HTTPS)',
    });

    new cdk.CfnOutput(this, 'S3BucketWebsiteUrl', {
      value: `http://${websiteBucket.bucketName}.s3-website-ap-northeast-1.amazonaws.com`,
      description: 'S3 Website URL (HTTP)',
    });

    new cdk.CfnOutput(this, 'SQSQueueUrl', {
      value: dataCollectionQueue.queueUrl,
      description: 'Data Collection SQS Queue URL',
    });

    new cdk.CfnOutput(this, 'UserPoolId', {
      value: userPool.userPoolId,
      description: 'Cognito User Pool ID',
    });

    new cdk.CfnOutput(this, 'UserPoolClientId', {
      value: userPoolClient.userPoolClientId,
      description: 'Cognito User Pool Client ID',
    });

    new cdk.CfnOutput(this, 'UserPoolDomain', {
      value: userPoolDomain.baseUrl(),
      description: 'Cognito User Pool Domain URL',
    });
  }
}
