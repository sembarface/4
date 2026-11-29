from decimal import Decimal

from scoring import POLICY, evaluate, payment_limits


def find_alternatives(data, jobs, original):
    if original['decision'] != 'DoNotGrantCredit':
        return [], None

    income, _, payment_limit = payment_limits(data, original, Decimal(POLICY['offerMaxDti']))
    if income <= 0:
        return [], 'Для подбора нужен положительный расчетный доход.'
    if payment_limit <= 0:
        return [], 'При текущих долгах и расходах нет запаса для нового платежа.'

    max_amount = min(int(Decimal(data['requestedAmount'])), POLICY['maxLoanAmount'])
    if max_amount < POLICY['minLoanAmount']:
        return [], 'Запрошенная сумма ниже минимальной суммы кредитного продукта.'

    alternatives = []
    for months in POLICY['loanTerms']:
        offer = best_for_term(data, jobs, original, months, max_amount, income, payment_limit)
        if offer:
            alternatives.append(offer)
    if not alternatives:
        return [], 'С доступным платежом и текущим баллом подобрать вариант в пределах кредитного продукта не удалось.'
    if len(alternatives) > 3:
        alternatives = [alternatives[0], alternatives[len(alternatives) // 2], alternatives[-1]]
    return alternatives, None


def best_for_term(data, jobs, original, months, max_amount, income, payment_limit):
    step = POLICY['offerAmountStep']
    low = (POLICY['minLoanAmount'] + step - 1) // step
    high = max_amount // step
    best = None
    # При фиксированном сроке большая сумма повышает платеж и не улучшает балл.
    while low <= high:
        middle = (low + high) // 2
        amount = middle * step
        result = evaluate({**data, 'requestedAmount': amount, 'termMonths': months}, jobs)
        payment = result['payment']
        if result['decision'] == 'GrantCredit' and payment <= payment_limit and payment < original['payment']:
            debt_payments = original['existing'] + payment
            best = {
                'amount': amount, 'months': months, 'payment': payment, 'total': payment * months,
                'dti': debt_payments / income, 'budget': income - original['expenses'] - debt_payments,
                'score': result['score'],
            }
            low = middle + 1
        else:
            high = middle - 1
    return best
