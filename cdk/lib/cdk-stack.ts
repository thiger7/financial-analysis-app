import * as cdk from 'aws-cdk-lib';
import * as lambda from 'aws-cdk-lib/aws-lambda';
import * as lambdaEventSources from 'aws-cdk-lib/aws-lambda-event-sources';
import * as iam from 'aws-cdk-lib/aws-iam';
import * as apigatewayv2 from 'aws-cdk-lib/aws-apigatewayv2';
import * as integrations from 'aws-cdk-lib/aws-apigatewayv2-integrations';
import * as ssm from 'aws-cdk-lib/aws-ssm';
import * as s3 from 'aws-cdk-lib/aws-s3';
import * as cloudfront from 'aws-cdk-lib/aws-cloudfront';
import * as origins from 'aws-cdk-lib/aws-cloudfront-origins';
import * as events from 'aws-cdk-lib/aws-events';
import * as targets from 'aws-cdk-lib/aws-events-targets';
import * as sqs from 'aws-cdk-lib/aws-sqs';
import { Construct } from 'constructs';

export class FinancialApiStack extends cdk.Stack {
  constructor(scope: Construct, id: string, props?: cdk.StackProps) {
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

    // DynamoDB読み取り権限をLambda関数に付与
    const dynamoDbPolicy = new iam.PolicyStatement({
      effect: iam.Effect.ALLOW,
      actions: [
        'dynamodb:Scan',
        'dynamodb:GetItem',
        'dynamodb:Query',
        'dynamodb:UpdateItem'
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
  }
}
