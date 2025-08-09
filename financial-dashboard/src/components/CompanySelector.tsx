import React, { useState } from 'react';
import { Company } from '../types';

interface CompanySelectorProps {
  companies: Company[];
  onCompanySelect: (companyName: string) => void;
  onCompanySearch: (query: string) => void;
  onCompanyComparison: (companyNames: string[]) => void;
  loading: boolean;
  searchQuery: string;
}

const CompanySelector: React.FC<CompanySelectorProps> = ({
  companies,
  onCompanySelect,
  onCompanySearch,
  onCompanyComparison,
  loading,
  searchQuery
}) => {
  const [selectedCompanies, setSelectedCompanies] = useState<string[]>([]);

  const handleSearch = (e: React.ChangeEvent<HTMLInputElement>) => {
    const query = e.target.value;
    onCompanySearch(query);
  };

  const handleCompanyToggle = (companyName: string) => {
    setSelectedCompanies(prev => {
      if (prev.includes(companyName)) {
        return prev.filter(name => name !== companyName);
      } else {
        return [...prev, companyName];
      }
    });
  };

  const handleComparison = () => {
    if (selectedCompanies.length >= 2) {
      onCompanyComparison(selectedCompanies);
    }
  };

  const clearSelection = () => {
    setSelectedCompanies([]);
  };

  return (
    <div className="company-selector">
      <div className="search-section">
        <h2>企業検索・選択</h2>
        <div className="search-input">
          <input
            type="text"
            placeholder="企業名で検索（例：アスクル、株式会社）"
            value={searchQuery}
            onChange={handleSearch}
            disabled={loading}
          />
          {loading && <span className="loading-indicator">検索中...</span>}
        </div>
        {companies.length > 0 && (
          <p className="results-count">{companies.length}社が見つかりました</p>
        )}
      </div>

      <div className="selection-section">
        <div className="selection-controls">
          <p>企業を選択してください（複数選択で比較可能）</p>
          {selectedCompanies.length > 0 && (
            <div className="selection-actions">
              <span className="selection-count">選択中: {selectedCompanies.length}社</span>
              <button onClick={clearSelection} className="clear-btn">
                選択クリア
              </button>
              {selectedCompanies.length >= 2 && (
                <button onClick={handleComparison} className="compare-btn">
                  企業比較 ({selectedCompanies.length}社)
                </button>
              )}
            </div>
          )}
        </div>

        <div className="companies-grid">
          {companies.map((company) => {
            const isSelected = selectedCompanies.includes(company.company_name);
            return (
              <div
                key={company.security_code}
                className={`company-card ${isSelected ? 'selected' : ''}`}
              >
                <div className="company-header">
                  <h3 className="company-name">{company.company_name}</h3>
                  <span className="security-code">証券コード: {company.security_code}</span>
                </div>
                {company.filing_dates.length > 1 ? (
                  <div className="filing-dates">
                    <p>決算年度: {company.available_years.join(', ')}年</p>
                    <p className="latest-filing">最新決算日: {company.latest_filing_date}</p>
                  </div>
                ) : (
                  <p className="filing-date">決算日: {company.latest_filing_date}</p>
                )}
                
                <div className="company-actions">
                  <button
                    onClick={() => onCompanySelect(company.company_name)}
                    className="detail-btn"
                    disabled={loading}
                  >
                    詳細表示
                  </button>
                  <button
                    onClick={() => handleCompanyToggle(company.company_name)}
                    className={`select-btn ${isSelected ? 'selected' : ''}`}
                  >
                    {isSelected ? '選択解除' : '比較選択'}
                  </button>
                </div>
              </div>
            );
          })}
        </div>

        {companies.length === 0 && !loading && searchQuery && (
          <div className="no-results">
            <p>「{searchQuery}」に該当する企業が見つかりませんでした。</p>
            <p>検索条件を変更してください。</p>
          </div>
        )}

        {companies.length === 0 && !loading && !searchQuery && (
          <div className="no-results">
            <p>企業データを読み込み中です...</p>
          </div>
        )}
      </div>
    </div>
  );
};

export default CompanySelector;