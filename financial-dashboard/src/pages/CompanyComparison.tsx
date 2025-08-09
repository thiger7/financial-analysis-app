import React, { useEffect } from 'react';
import { useSearchParams, useNavigate } from 'react-router-dom';
import useSWR from 'swr';
import { apiService } from '../services/api';
import { ComparisonData } from '../types';
import CompanyComparison from '../components/CompanyComparison';

const CompanyComparisonPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  
  const companyNames = searchParams.get('companies')?.split(',').map(name => decodeURIComponent(name)) || [];

  const { data: comparisonCompanies = [], error, isLoading } = useSWR<ComparisonData[]>(
    companyNames.length >= 2 ? ['compare', companyNames.join(',')] : null,
    async () => {
      console.log('SWR fetching comparison:', companyNames);
      return await apiService.compareCompanies(companyNames);
    }
  );

  useEffect(() => {
    if (companyNames.length < 2) {
      navigate('/');
    }
  }, [companyNames, navigate]);

  if (isLoading) {
    return (
      <div style={{ 
        display: 'flex', 
        justifyContent: 'center', 
        alignItems: 'center', 
        minHeight: '50vh',
        fontSize: '1.2rem',
        color: '#666'
      }}>
        比較データを読み込んでいます...
      </div>
    );
  }

  if (error) {
    return (
      <div style={{ padding: '2rem', textAlign: 'center' }}>
        <div style={{ 
          backgroundColor: '#fed7d7', 
          color: '#c53030', 
          padding: '1rem', 
          borderRadius: '8px',
          marginBottom: '1rem'
        }}>
          ⚠️ データの取得に失敗しました: {error.message}
        </div>
        <button
          onClick={() => navigate('/')}
          style={{
            padding: '0.75rem 1.5rem',
            backgroundColor: '#667eea',
            color: 'white',
            border: 'none',
            borderRadius: '6px',
            fontSize: '1rem',
            cursor: 'pointer'
          }}
        >
          トップページに戻る
        </button>
      </div>
    );
  }

  if (companyNames.length < 2) {
    return (
      <div style={{ padding: '2rem', textAlign: 'center' }}>
        <div style={{ color: '#666', marginBottom: '1rem' }}>
          比較するには2社以上選択してください
        </div>
        <button
          onClick={() => navigate('/')}
          style={{
            padding: '0.75rem 1.5rem',
            backgroundColor: '#667eea',
            color: 'white',
            border: 'none',
            borderRadius: '6px',
            fontSize: '1rem',
            cursor: 'pointer'
          }}
        >
          トップページに戻る
        </button>
      </div>
    );
  }

  return (
    <div style={{ maxWidth: '1200px', margin: '0 auto', padding: '0 20px' }}>
      {/* ナビゲーションバー */}
      <div style={{
        backgroundColor: 'white',
        padding: '1rem',
        marginBottom: '2rem',
        borderRadius: '12px',
        boxShadow: '0 2px 10px rgba(0, 0, 0, 0.1)',
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center'
      }}>
        <button
          onClick={() => navigate('/')}
          style={{
            padding: '0.5rem 1rem',
            backgroundColor: '#e2e8f0',
            color: '#4a5568',
            border: 'none',
            borderRadius: '6px',
            cursor: 'pointer',
            fontSize: '0.9rem',
            display: 'flex',
            alignItems: 'center',
            gap: '0.5rem'
          }}
        >
          ← 企業一覧に戻る
        </button>
        
        <div style={{ fontSize: '1.1rem', color: '#2d3748', fontWeight: '500' }}>
          企業比較ページ ({companyNames.length}社)
        </div>
        
        <div></div> {/* スペーサー */}
      </div>

      {/* 企業比較コンポーネント */}
      {comparisonCompanies.length > 0 && (
        <CompanyComparison companies={comparisonCompanies} />
      )}
    </div>
  );
};

export default CompanyComparisonPage;