#include "hal_gpio.h"
#include "stm32l433xx.h"
#include "tusb.h"

// Stock 0B 02 handoff markers (see research: the app writes these, then resets;
// the flash-resident PFU bootloader consumes them). Kept reserved by the linker.
#define STUDIO_HANDOFF_MARKER0 0xAEDEAEDEUL
#define STUDIO_HANDOFF_MARKER1 0x0D15EA5EUL
#define STUDIO_HANDOFF_ADDR0 ((volatile uint32_t *)0x2000FFF8UL)
#define STUDIO_HANDOFF_ADDR1 ((volatile uint32_t *)0x2000FFFCUL)

void USB_IRQHandler(void) {
    tud_int_handler(0);
}

void platform_init(void) {
    // 1. HSI16 on (PLL source).
    RCC->CR |= RCC_CR_HSION;
    while (!(RCC->CR & RCC_CR_HSIRDY)) {
    }

    // 2. HSI48 on (USB 48 MHz clock, crystal-less).
    RCC->CRRCR |= RCC_CRRCR_HSI48ON;
    while (!(RCC->CRRCR & RCC_CRRCR_HSI48RDY)) {
    }

    // 3. Power: VOS Range 1 (1.2 V) for up to 80 MHz.
    RCC->APB1ENR1 |= RCC_APB1ENR1_PWREN;
    (void)RCC->APB1ENR1;
    PWR->CR1 = (PWR->CR1 & ~PWR_CR1_VOS) | PWR_CR1_VOS_0;
    while (PWR->SR2 & PWR_SR2_VOSF) {
    }

    // 4. Flash latency: 2 wait states for 40 MHz @ Range 1 (matches stock).
    FLASH->ACR = (FLASH->ACR & ~FLASH_ACR_LATENCY) | FLASH_ACR_LATENCY_2WS;
    while ((FLASH->ACR & FLASH_ACR_LATENCY) != FLASH_ACR_LATENCY_2WS) {
    }

    // 5. PLL: HSI16 / M1 * N10 / R2 = 80 MHz SYSCLK (matches stock 0x01000a02).
    RCC->PLLCFGR = 0x01000a02UL;
    RCC->CR |= RCC_CR_PLLON;
    while (!(RCC->CR & RCC_CR_PLLRDY)) {
    }

    // 6. Select PLL as SYSCLK; HCLK = SYSCLK/2 = 40 MHz (HPRE /2, matches stock).
    //     PCLK1/PCLK2 = HCLK.
    RCC->CFGR = (RCC->CFGR & ~(RCC_CFGR_SW | RCC_CFGR_HPRE | RCC_CFGR_PPRE1 | RCC_CFGR_PPRE2)) |
                RCC_CFGR_SW_PLL | RCC_CFGR_HPRE_DIV2;
    while ((RCC->CFGR & RCC_CFGR_SWS) != RCC_CFGR_SWS_PLL) {
    }
    SystemCoreClock = 40000000;

    // 7. CLK48 = HSI48 for USB FS (CCIPR CLK48SEL = 0).
    RCC->CCIPR &= ~RCC_CCIPR_CLK48SEL;

    // 8. GPIO clocks for the matrix + USB (A/B/C/D/H).
    RCC->AHB2ENR |= RCC_AHB2ENR_GPIOAEN | RCC_AHB2ENR_GPIOBEN | RCC_AHB2ENR_GPIOCEN |
                    RCC_AHB2ENR_GPIODEN | RCC_AHB2ENR_GPIOHEN;
    (void)RCC->AHB2ENR;

    // 9. USB FS device clock + NVIC.
    RCC->APB1ENR1 |= RCC_APB1ENR1_USBFSEN;
    NVIC_SetPriority(USB_IRQn, 2);
}

void platform_system_reset(void) {
    NVIC_SystemReset();
}

// Enter the PFU boot mode (stock 0B 02 handoff): write the SRAM markers that the
// flash-resident bootloader checks, then request a system reset.
void platform_bootloader_jump(void) {
    __disable_irq();
    *STUDIO_HANDOFF_ADDR0 = STUDIO_HANDOFF_MARKER0;
    *STUDIO_HANDOFF_ADDR1 = STUDIO_HANDOFF_MARKER1;
    __DSB();
    SCB->AIRCR = (0x5FAUL << SCB_AIRCR_VECTKEY_Pos) | (SCB->AIRCR & SCB_AIRCR_PRIGROUP_Msk) |
                 SCB_AIRCR_SYSRESETREQ_Msk;
    __DSB();
    for (;;) {
        __WFI();
    }
}
