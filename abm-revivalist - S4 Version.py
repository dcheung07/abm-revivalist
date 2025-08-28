import pandas as pd
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parents[1] / "Extract from HANA"))
sys.path.insert(0,str(Path(__file__).parents[1] / "process_timer"))
from extract_from_hana import *
from datetime import *
from process_timer import *

workflow_start_time = time.time()
mode = 'test'
environment = 'HP1'
script_path = Path(__file__).parents[0]
input_path = script_path / 'Inputs'
output_path = script_path / 'Outputs' / datetime.datetime.now().strftime('%Y-%m-%d')
if not output_path.exists():
    output_path.mkdir(parents=True)

def run_for_quarter(fiscal_quarter_start,fiscal_quarter_end):

    if not (output_path/fiscal_quarter_end).exists():
        (output_path/fiscal_quarter_end).mkdir(parents=True)

    # Define Fiscal Quarter End
    fiscal_quarter_end = fiscal_quarter_end
    fiscal_quarter_start = fiscal_quarter_start
    fiscal_quarter_end_datetime = pd.to_datetime(fiscal_quarter_end,format='%Y%m%d')
    fiscal_quarter_start_datetime = pd.to_datetime(fiscal_quarter_start,format='%Y%m%d')
    snapshot_type = 'snapshot'
    snapshot_date = pd.to_datetime(fiscal_quarter_end,format='%Y%m%d').strftime('%Y%m%d')
    snapshot_date = (pd.to_datetime(fiscal_quarter_end,format='%Y%m%d') - timedelta(days=6)).strftime('%Y%m%d')

    # revivalist_file = pd.read_excel(input_path / 'ABM revival abm_perf_rtp1_merged 08-31-24 (accept tab).xlsx',
                                    # sheet_name = 'accept Q3 only', 
                                    # sheet_name = 'export (10)',
                                    # converters={'subscription_id':str})
    revivalist_file = pd.read_csv(input_path / 'ABM revival abm_perf_rtp1_merged 06-02-25.csv', converters={'subscription_id':str,'date_date':str,'process_date':str})
    revivalist_file.fillna(0,inplace=True)
    revivalist_file['date_date'] = pd.to_datetime(revivalist_file['date_date'],format='%Y-%m-%d',errors='coerce')
    revivalist_file['process_date'] = pd.to_datetime(revivalist_file['process_date'],format='%Y-%m-%d',errors='coerce')
    revivalist_file.fillna(pd.to_datetime('20000101',format='%Y%m%d'),inplace=True)

    # Filter Using Process Date
    # revivalist_file_filtered_for_CQ = revivalist_file[(revivalist_file['process_date']>=fiscal_quarter_start)&(revivalist_file['process_date']<=fiscal_quarter_end)]

    # Filter Using Date_Date and Pivot 4.1
    revivalist_file_filtered_for_CQ = revivalist_file[(revivalist_file['date_date']>=fiscal_quarter_start_datetime)&(revivalist_file['date_date']<=fiscal_quarter_end_datetime)
                                                    &((revivalist_file['gross_new_subs']>0) | (revivalist_file['reactivated_subs']>0))]

    sales_orders = revivalist_file_filtered_for_CQ['subscription_id'].tolist()
    sales_orders_df = pd.DataFrame(sales_orders)
    sales_orders_df.to_csv(output_path / fiscal_quarter_end / f'revivalist subscription ids {fiscal_quarter_end}.csv',index=False)

    live_query = f'select \
    SALESORDNUM, \
    SALESORDITEM, \
    PROFIT_CENTER, \
    "MAJOR_PRODUCT_CONFIG_description", \
    DOC_CURR, \
    SELLINCH_TEXT, \
    REGION_TEXT, \
    FORECASTING_QTR_YEAR, \
    sum(NET_VALUE_DOC), \
    sum(RATABLE_BACKLOG_USD), \
    sum(NET_VALUE_USD) \
    from _SYS_BIC."finance-s4h.waterfall/CA_DEFERRED_REVENUE" \
    where DATA_SOURCE <> \'DEFREV TYPE B\' \
    and DATA_SOURCE = \'UNBILLED\' \
    and (SALESORDNUM || SALESORDITEM) IN({format_for_where(sales_orders)}) \
    and SALESDOCTYPE = \'ZCSB\' \
    and BILL_PLAN_BLOCK = \'\' \
    group by SALESORDNUM, SALESORDITEM, PROFIT_CENTER, "MAJOR_PRODUCT_CONFIG_description", DOC_CURR, SELLINCH_TEXT, REGION_TEXT, FORECASTING_QTR_YEAR'

    snapshot_query = f'select \
    SALESORDNUM, \
    SALESORDITEM, \
    PROFIT_CENTER, \
    "MAJOR_PRODUCT_CONFIG_description", \
    DOC_CURR, \
    SELLINCH_TEXT, \
    REGION_TEXT, \
    FORECASTING_YR_AND_QTR_DESC, \
    sum(NET_VALUE_DOC), \
    sum(RATABLE_BACKLOG_USD), \
    sum(NET_VALUE_USD) \
    from _SYS_BIC."finance-s4h.waterfall/CA_REVENUE_UNBILLED_SNAPSHOT" \
    where DATA_SOURCE <> \'DEFREV TYPE B\' \
    and DATA_SOURCE = \'UNBILLED\' \
    and concat(SALESORDNUM,SALESORDITEM) IN({format_for_where(sales_orders)}) \
    and SALESDOCTYPE = \'ZCSB\' \
    and DATE_YYYYMMDD = \'{snapshot_date}\' \
    and BILL_PLAN_BLOCK = \'\' \
    group by SALESORDNUM, SALESORDITEM, PROFIT_CENTER, "MAJOR_PRODUCT_CONFIG_description", DOC_CURR, SELLINCH_TEXT, REGION_TEXT, FORECASTING_YR_AND_QTR_DESC'

    deferred_query = f'SELECT \
    SALESORDNUM,SALESORDITEM,sum(DEFERRED_USD) \
    FROM _SYS_BIC."finance-s4h.waterfall/CA_DEFERRED_REVENUE_WO_UNBILLED" \
    WHERE concat(SALESORDNUM,SALESORDITEM) IN({format_for_where(sales_orders)}) \
    AND LEFT(FORECASTING_QTR_YEAR,4) <= \'2024\' \
    AND FORECASTING_QTR_YEAR NOT IN(\'2024-Q4\') \
    GROUP BY SALESORDNUM,SALESORDITEM'

    save_to_csv(f"revivalist ub {snapshot_type} {fiscal_quarter_end}",live_query if snapshot_type == "live" else snapshot_query,mode,environment,output_path/fiscal_quarter_end)
    save_to_csv(f"revivalist deferred {snapshot_type} {fiscal_quarter_end}",deferred_query,mode,environment,output_path/fiscal_quarter_end)

    # Query UB on Block Code
    block_query = f'select \
    SALESORDNUM, \
    SALESORDITEM, \
    PROFIT_CENTER, \
    "MAJOR_PRODUCT_CONFIG_description", \
    DOC_CURR, \
    SELLINCH_TEXT, \
    REGION_TEXT, \
    FORECASTING_QTR_YEAR, \
    sum(NET_VALUE_DOC), \
    sum(RATABLE_BACKLOG_USD), \
    sum(NET_VALUE_USD) \
    from _SYS_BIC."finance-s4h.waterfall/CA_DEFERRED_REVENUE" \
    where DATA_SOURCE <> \'DEFREV TYPE B\' \
    and DATA_SOURCE = \'UNBILLED\' \
    and (SALESORDNUM || SALESORDITEM) IN({format_for_where(sales_orders)}) \
    and SALESDOCTYPE = \'ZCSB\' \
    and BILL_PLAN_BLOCK != \'\' \
    group by SALESORDNUM, SALESORDITEM, PROFIT_CENTER, "MAJOR_PRODUCT_CONFIG_description", DOC_CURR, SELLINCH_TEXT, REGION_TEXT, FORECASTING_QTR_YEAR'

    snapshot_block_query = 'abc'

    # save_to_csv("revivalist ub on block",block_query,mode,environment,output_path)

if __name__ == "__main__":
    # run_for_quarter('20250531','20250829')
    run_for_quarter('20250301','20250530')
    # run_for_quarter('20250531','20250829')
    # run_for_quarter('20250531','20250829')