from utils.helpers import format_price

class InvoiceCalculator:
    @staticmethod
    def calculate_total(items):
        total = 0
        for item in items:
            total += item.total_price
        return total
    
    @staticmethod
    def calculate_final(total, discount, tax_amount=0):
        if discount < 0:
            discount = 0
        if tax_amount < 0:
            tax_amount = 0
        final = total - discount + tax_amount
        if final < 0:
            final = 0
        return final
    
    @staticmethod
    def calculate_item_total(quantity, unit_price):
        if quantity < 0:
            quantity = 0
        if unit_price < 0:
            unit_price = 0
        return quantity * unit_price
    
    @staticmethod
    def get_summary(items, discount):
        total = InvoiceCalculator.calculate_total(items)
        final = InvoiceCalculator.calculate_final(total, discount)
        return {
            'total': total,
            'discount': discount,
            'final': final,
            'total_formatted': format_price(total),
            'final_formatted': format_price(final)
        }