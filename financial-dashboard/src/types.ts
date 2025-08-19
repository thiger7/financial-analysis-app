// APIレスポンスの型定義

export interface Company {
  company_name: string;
  security_code: string;
  filing_dates: string[];
  latest_filing_date: string;
  available_years: string[];
}

export interface CompanyType {
  type: string;
  description: string;
  health_score: number;
  color: string;
}

export interface FinancialData {
  company_name: string;
  security_code: string;
  filing_date: string;
  created_at: string;
  available_years: string[];
  revenue: number;
  gross_profit: number;
  operating_profit: number;
  net_income: number;
  assets: number;
  liabilities: number;
  net_assets: number;
  operating_cf: number;
  investing_cf: number;
  financing_cf: number;
  equity_ratio: number;
  company_type: CompanyType;
  analytics?: string | null;  // AI分析結果（キャッシュ済みの場合）
}

export interface ComparisonData {
  company_name: string;
  revenue: number;
  operating_profit: number;
  net_income: number;
  assets: number;
  equity_ratio: number;
  company_type: CompanyType;
}

export interface ApiResponse<T> {
  companies?: T[];
  count?: number;
  search_term?: string;
  error?: string;
}