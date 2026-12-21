"""Exact token prices in the unit expected by the AGIOne TOKEN pricing API."""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import json
import re

from .client import Blocked
from .schema import MEMBERS, STRATEGIES


def price_key(code, direction):
    return f'AGIONE_PRICE_{code.upper().replace("-", "_")}_{direction.upper()}_PER_MTOK'


@dataclass(frozen=True)
class TokenPrices:
    input: Decimal
    output: Decimal

    def config(self):
        # 只插入预先校验过的十进制数，保留 JSON 数字精度，不经过浮点转换。
        inp, out = format(self.input, 'f'), format(self.output, 'f')
        return ('{"price_compare_enabled":false,"token_billing":{"cache_enabled":false,'
                '"tier_enabled":false,"price_matrix":[{"conditions":{},"prices":'
                f'{{"input":{{"unit_price":{inp}}},"output":{{"unit_price":{out}}}}}'
                '}]},"websearch_billing":{"enabled":false}}')


def load_prices(env):
    codes = [code for code,_ in MEMBERS] + [slug for slug,_,_ in STRATEGIES]
    prices = {}
    errors = []
    for code in codes:
        values = []
        for side in ('input','output'):
            key = price_key(code,side)
            raw = env.get(key,'').strip()
            if not re.fullmatch(r'[0-9]{1,7}(?:\.[0-9]{1,6})?',raw) or Decimal(raw) <= 0:
                errors.append(key)
            else:
                values.append(Decimal(raw))
        if len(values)==2:
            prices[code] = TokenPrices(*values)
    if errors:
        raise Blocked('Set positive token unit prices (up to six decimal places) in .env: ' + ', '.join(errors))
    return prices


def read_price_contract(config):
    """Normalize equivalent decimal formats and disabled optional pricing features."""
    invalid = dict(inputUnitPrice=None,outputUnitPrice=None,tokenPricingShape=False)
    try:
        root = json.loads(config,parse_float=Decimal) if isinstance(config,str) else config
        if not isinstance(root,dict):
            return invalid
        main = root['token_billing']
        matrix = main['price_matrix']
        if not isinstance(matrix,list) or len(matrix)!=1 or not isinstance(matrix[0],dict):
            return invalid
        line = matrix[0]
        prices = line['prices']
        def amount(side):
            raw = prices[side]['unit_price']
            if isinstance(raw,bool):
                return None
            value = Decimal(str(raw))
            return value if value.is_finite() and value > 0 else None
        shape = (set(root) <= {'token_billing','price_compare_enabled','websearch_billing'}
                 and set(main) <= {'price_matrix','cache_enabled','tier_enabled','price_compare_enabled'}
                 and set(line) <= {'conditions','prices'} and not line.get('conditions')
                 and set(prices)=={'input','output'}
                 and all(set(prices[side])=={'unit_price'} for side in ('input','output'))
                 and not any(root.get(k) for k in ('price_compare_enabled',))
                 and not any(main.get(k) for k in ('cache_enabled','tier_enabled','price_compare_enabled'))
                 and (root.get('websearch_billing') is None or root['websearch_billing']=={'enabled':False}))
        return dict(inputUnitPrice=amount('input'),outputUnitPrice=amount('output'),tokenPricingShape=shape)
    except (AttributeError, InvalidOperation, KeyError, TypeError, ValueError):
        return invalid
