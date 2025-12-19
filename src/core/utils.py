import datetime
import decimal

def clean_db_results(result):

    if result is None:
        return result
    if isinstance(result, list):
        return [clean_db_results(row) for row in result]
    
    cleaned_row = {}
    for key, value in result.items():
        if isinstance(value, (datetime.date, decimal.Decimal)):
            cleaned_row[key] = str(value)
        else:
            cleaned_row[key] = value
    return cleaned_row
