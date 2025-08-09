import React from 'react';
import { ComparisonData } from '../types';

interface CompanyComparisonProps {
  companies: ComparisonData[];
}

const CompanyComparison: React.FC<CompanyComparisonProps> = ({ companies }) => {
  return (
    <div className="company-comparison">
      <h2>企業比較 ({companies.length}社)</h2>
      
      <div className="comparison-grid">
        {companies.map((company, index) => (
          <div key={index} className="comparison-card">
            <h3>{company.company_name}</h3>
            <div className="company-type-badge" style={{ backgroundColor: company.company_type.color }}>
              {company.company_type.type}
            </div>
            
            <div className="comparison-metrics">
              <div className="metric">
                <span className="label">売上高</span>
                <span className="value">{(company.revenue / 1000000000).toFixed(1)}億円</span>
              </div>
              <div className="metric">
                <span className="label">営業利益</span>
                <span className="value">{(company.operating_profit / 1000000000).toFixed(1)}億円</span>
              </div>
              <div className="metric">
                <span className="label">当期純利益</span>
                <span className="value">{(company.net_income / 1000000000).toFixed(1)}億円</span>
              </div>
              <div className="metric">
                <span className="label">自己資本比率</span>
                <span className="value">{company.equity_ratio.toFixed(1)}%</span>
              </div>
              <div className="metric">
                <span className="label">健全性スコア</span>
                <span className="value">{company.company_type.health_score}/5</span>
              </div>
            </div>
          </div>
        ))}
      </div>

      <div className="charts-placeholder">
        <p>📊 比較グラフ機能は次のステップで実装予定です</p>
        <ul>
          <li>売上高・利益比較</li>
          <li>財務指標レーダーチャート</li>
          <li>企業タイプ分布</li>
        </ul>
      </div>
    </div>
  );
};

export default CompanyComparison;