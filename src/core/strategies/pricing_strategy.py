from abc import ABC, abstractmethod
from decimal import Decimal

class PricingStrategy(ABC):
    
    @abstractmethod
    def calculate(self, count: int, price1: Decimal, price2: Decimal) -> Decimal:
        pass

class LinearPricingStrategy(PricingStrategy):
    
    def calculate(self, count: int, price1: Decimal, price2: Decimal = Decimal(0)) -> Decimal:
        return Decimal(count) * price1

class PairDiscountPricingStrategy(PricingStrategy):
    
    def calculate(self, count: int, price1: Decimal, price2: Decimal) -> Decimal:
       
        if not price2 or price2 <= 0:
            return Decimal(count) * price1
            
        num_pairs = count // 2
        remaining = count % 2
        
        total_pairs_cost = num_pairs * (price1 + price2)
        remaining_cost = remaining * price1
        
        return total_pairs_cost + remaining_cost

class FeeCalculator:
   
    def __init__(self, auto_strategy: PricingStrategy, moto_strategy: PricingStrategy):
        self.auto_strategy = auto_strategy
        self.moto_strategy = moto_strategy

    def calculate_total_fee(self, contract_details):
        total = Decimal(0)
        
       
        try:
            p1_auto = Decimal(contract_details.get('precio_primer_estacionamiento_auto') or '0')
            p2_auto = Decimal(contract_details.get('precio_segundo_estacionamiento_auto') or '0')
            count_auto = contract_details.get('autos_count', 0)
            
            p1_moto = Decimal(contract_details.get('precio_estacionamiento_moto') or '0')
            p2_moto = Decimal(contract_details.get('precio_segundo_estacionamiento_moto') or '0')
            count_moto = contract_details.get('motos_count', 0)
        except (ValueError, TypeError):
            return Decimal(0)

        
        total += self.auto_strategy.calculate(count_auto, p1_auto, p2_auto)
        total += self.moto_strategy.calculate(count_moto, p1_moto, p2_moto)
        
        return total
