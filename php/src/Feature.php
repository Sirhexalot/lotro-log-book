<?php

declare(strict_types=1);

namespace Llb;

/**
 * Switches that are turned on deliberately, never by a visitor.
 *
 * The chat guide and its start-page block wait until the MCP endpoint was
 * tested with a real client. Release 2 flips the constant; an environment
 * variable only helps on a developer machine, it is never set on the host.
 */
final class Feature
{
    /** Start-page block, guide pages, footer link and llms.txt entry. */
    public const KI_SEITEN = true;

    /**
     * Local component gallery (`/de/bausteine/`). Never on for a visitor: the
     * release check refuses a build that would publish it.
     */
    public const BAUSTEINE = false;

    public static function bausteine(): bool
    {
        $value = getenv('LLB_BAUSTEINE');
        if ($value === '1' || strtolower((string) $value) === 'true') {
            return true;
        }
        return self::BAUSTEINE;
    }

    public static function kiSeiten(): bool
    {
        $value = getenv('LLB_KI_SEITEN');
        if ($value === '1' || strtolower((string) $value) === 'true') {
            return true;
        }
        return self::KI_SEITEN;
    }
}
