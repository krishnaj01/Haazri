import React, { useState, useRef, useEffect, useLayoutEffect } from 'react'
import { createPortal } from 'react-dom'
import { SearchBar } from '@/components/ui/SearchBar'
import { Checkbox } from '@/components/ui/Checkbox'
import { Chip } from '@/components/ui/Chip'
import { Typography } from '@/components/Typography'
import { getIconComponent } from '@/utils/utilityFunction'

type SelectSize = 'xs' | 'sm' | 'md' | 'lg'
type SelectVariant = 'bordered' | 'ghost' | 'primary' | 'secondary' | 'accent' | 'info' | 'success' | 'warning' | 'error'

interface SelectOption {
  value: string
  label: string
  disabled?: boolean
}

interface SelectProps extends Omit<React.SelectHTMLAttributes<HTMLSelectElement>, 'size' | 'onChange'> {
  label?: string
  error?: string
  helperText?: string
  size?: SelectSize
  variant?: SelectVariant
  options: SelectOption[]
  placeholder?: string
  multiSelect?: boolean
  value?: string | string[]
  onChange?: (value: string | string[]) => void
  /** Accessible name when the visible label is rendered elsewhere (e.g. table filters). */
  ariaLabel?: string
}

export const Select: React.FC<SelectProps> = ({
  label,
  error,
  helperText,
  size = 'md',
  variant = 'bordered',
  options,
  placeholder = 'Select…',
  multiSelect = false,
  value,
  ariaLabel,
  onChange,
  className = ''
}) => {
  const [isOpen, setIsOpen] = useState(false)
  const [searchTerm, setSearchTerm] = useState('')
  const [selectedValues, setSelectedValues] = useState<string[]>([])
  const dropdownRef = useRef<HTMLDivElement>(null)
  const triggerRef = useRef<HTMLDivElement>(null)
  const menuRef = useRef<HTMLDivElement>(null)
  const [menuStyle, setMenuStyle] = useState<React.CSSProperties>({ visibility: 'hidden' })

  // Filter options based on search term
  const filteredOptions = options.filter(option =>
    option.label.toLowerCase().includes(searchTerm.toLowerCase()) ||
    option.value.toLowerCase().includes(searchTerm.toLowerCase())
  )

  // Handle clicking outside to close dropdown
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      const target = event.target as Node
      if (dropdownRef.current && !dropdownRef.current.contains(target) && !menuRef.current?.contains(target)) {
        setIsOpen(false)
        setSearchTerm('')
      }
    }

    document.addEventListener('mousedown', handleClickOutside)
    return () => {
      document.removeEventListener('mousedown', handleClickOutside)
    }
  }, [])

  // The menu is portalled with fixed positioning so modals and scroll containers can't clip it.
  useLayoutEffect(() => {
    if (!isOpen || !triggerRef.current) return
    const place = () => {
      const r = triggerRef.current!.getBoundingClientRect()
      const below = window.innerHeight - r.bottom
      const menuHeight = menuRef.current?.offsetHeight ?? 320
      const up = below < Math.min(menuHeight, 320) + 8 && r.top > below
      setMenuStyle({
        left: r.left,
        // At least the trigger's width; wider when an option needs it, but never off-screen.
        minWidth: r.width,
        width: 'max-content',
        maxWidth: Math.max(r.width, window.innerWidth - r.left - 8),
        ...(up ? { bottom: window.innerHeight - r.top + 4 } : { top: r.bottom + 4 }),
        visibility: 'visible',
      })
    }
    place()
    const onScroll = (e: Event) => {
      if (menuRef.current?.contains(e.target as Node)) return
      place()
    }
    window.addEventListener('scroll', onScroll, true)
    window.addEventListener('resize', place)
    return () => {
      window.removeEventListener('scroll', onScroll, true)
      window.removeEventListener('resize', place)
    }
  }, [isOpen, searchTerm])

  // Update selectedValues when value prop changes
  useEffect(() => {
    const newSelectedValues = multiSelect
      ? (Array.isArray(value) ? value : value ? [value] : [])
      : (value ? [typeof value === 'string' ? value : value[0] || ''] : [])

    // Only update if the values are actually different
    const currentValuesString = JSON.stringify(selectedValues.sort())
    const newValuesString = JSON.stringify(newSelectedValues.sort())

    if (currentValuesString !== newValuesString) {
      setSelectedValues(newSelectedValues)
    }
  }, [value, multiSelect])

  const handleOptionSelect = (optionValue: string) => {
    let newSelectedValues: string[]

    if (multiSelect) {
      if (selectedValues.includes(optionValue)) {
        newSelectedValues = selectedValues.filter(v => v !== optionValue)
      } else {
        newSelectedValues = [...selectedValues, optionValue]
      }
    } else {
      newSelectedValues = [optionValue]
      setIsOpen(false)
      setSearchTerm('')
    }

    setSelectedValues(newSelectedValues)
    onChange?.(multiSelect ? newSelectedValues : newSelectedValues[0] || '')
  }

  const handleRemoveChip = (valueToRemove: string) => {
    const newSelectedValues = selectedValues.filter(v => v !== valueToRemove)
    setSelectedValues(newSelectedValues)
    onChange?.(multiSelect ? newSelectedValues : newSelectedValues[0] || '')
  }

  const handleClearAll = () => {
    setSelectedValues([])
    onChange?.(multiSelect ? [] : '')
    setSearchTerm('')
  }

  const getSelectedLabels = () => {
    return selectedValues.map(val => {
      const option = options.find(opt => opt.value === val)
      return option ? option.label : val
    })
  }

  const selectClasses = [
    'select',
    `select-${variant}`,
    `select-${size}`,
    error && 'select-error',
    'w-full',
    className
  ].filter(Boolean).join(' ')

  // An option whose value is '' (e.g. "All departments") is a real choice, not "nothing selected".
  const emptyOption = options.find(opt => opt.value === '')
  const hasSelection = selectedValues.length > 0
  const displayText = hasSelection
    ? (multiSelect ? `${selectedValues.length} selected` : getSelectedLabels()[0])
    : (!multiSelect && emptyOption ? emptyOption.label : placeholder)
  const showSearch = options.length > 8
  const isSelected = (val: string) => selectedValues.includes(val) || (!multiSelect && !hasSelection && val === '')

  return (
    <div className="form-control w-full">
      {label && (
        <label className="label">
          <span className="label-text">{label}</span>
        </label>
      )}

      <div ref={dropdownRef} className="relative">
        {/* Select Input */}
        <div
          ref={triggerRef}
          role="combobox"
          aria-expanded={isOpen}
          aria-label={ariaLabel ?? label ?? placeholder}
          tabIndex={0}
          className={`${selectClasses} flex items-center justify-between cursor-pointer`}
          onClick={() => setIsOpen(!isOpen)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); setIsOpen(!isOpen) }
            if (e.key === 'Escape') setIsOpen(false)
          }}
        >
          <span className={`truncate ${hasSelection || (!multiSelect && emptyOption) ? '' : 'text-base-content/65'}`}>
            {displayText}
          </span>
        </div>

        {/* Selected Options as Chips */}
        {multiSelect && selectedValues.length > 0 && (
          <div className="flex flex-wrap gap-2 mt-2">
            {selectedValues.map((val) => {
              const option = options.find(opt => opt.value === val)
              return (
                <Chip
                  key={val}
                  size="sm"
                  variant="primary"
                  onRemove={() => handleRemoveChip(val)}
                >
                  {option?.label || val}
                </Chip>
              )
            })}
          </div>
        )}

        {/* Dropdown Content */}
        {isOpen && createPortal(
          <div ref={menuRef} style={menuStyle} className="fixed z-[1000] bg-base-100 text-base-content border border-base-300 rounded-lg shadow-lg max-h-80 overflow-hidden">
            {showSearch && (
              <div className="p-2 border-b border-base-300">
                <SearchBar
                  autoFocus
                  value={searchTerm}
                  onChange={(e) => setSearchTerm(e.target.value)}
                  onClear={() => setSearchTerm('')}
                  placeholder="Search…"
                  width="w-full"
                />
              </div>
            )}

            {/* Options List */}
            <div role="listbox" className="max-h-60 overflow-y-auto py-1">
              {filteredOptions.length > 0 ? (
                filteredOptions.map((option) => (
                  <div
                    key={option.value}
                    role="option"
                    aria-selected={isSelected(option.value)}
                    className={`px-3 py-2 hover:bg-base-200 cursor-pointer flex items-center gap-3 ${isSelected(option.value) && !multiSelect ? 'bg-primary/10 font-medium' : ''} ${option.disabled ? 'opacity-50 cursor-not-allowed' : ''
                      }`}
                    onClick={() => !option.disabled && handleOptionSelect(option.value)}
                  >
                    {multiSelect && (
                      <Checkbox
                        checked={selectedValues.includes(option.value)}
                        onChange={() => !option.disabled && handleOptionSelect(option.value)}
                        disabled={option.disabled}
                        size="sm"
                      />
                    )}
                    <Typography variant="body2" className="flex-1 truncate">
                      {option.label}
                    </Typography>
                    {!multiSelect && isSelected(option.value) && getIconComponent('Check', 16, 'text-primary shrink-0')}
                  </div>
                ))
              ) : (
                <div className="p-3 text-center">
                  <Typography variant="body2" className="text-base-content/65">
                    No options found
                  </Typography>
                </div>
              )}
            </div>

            {/* Clear Button */}
            {multiSelect && selectedValues.length > 0 && (
              <div className="p-3 border-t border-base-300">
                <button
                  type="button"
                  className="btn btn-outline btn-sm w-full"
                  onClick={handleClearAll}
                >
                  Clear All
                </button>
              </div>
            )}
          </div>,
          document.body
        )}
      </div>

      {(error || helperText) && (
        <label className="label">
          <Typography
            variant="caption"
            className={`label-text-alt ${error ? 'text-error' : ''}`}
          >
            {error || helperText}
          </Typography>
        </label>
      )}
    </div>
  )
}